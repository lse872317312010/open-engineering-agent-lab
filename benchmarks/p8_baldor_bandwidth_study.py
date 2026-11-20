"""Use Optuna to select a guarded drive bandwidth and score frozen new workloads."""

import argparse
import math
from concurrent.futures import ThreadPoolExecutor
from importlib.metadata import version
from pathlib import Path

import numpy as np
from p8_baldor_guarded_study import (
    drive_command,
    read_json,
    run_case,
    verify_measured_study,
    write_json,
)
from p8_baldor_numerics import sample_control_states
from p8_fit_external import file_hash
from p8_run_external_drive import positive, validate_fit
from scipy.integrate import trapezoid


def score_trajectory(path, config, protocol):
    period = protocol["control_period_s"]
    duration = config["duration_s"]
    states = sample_control_states(path, duration, period, protocol["time_match_tolerance_s"])
    first_sample = round(protocol["speed_step_after_s"] / period) + 1
    speed = states["speed_rad_s"][first_sample:]
    reference = config["speed_reference_rad_s"]
    if reference == 0 or len(speed) < 2 or not np.isfinite(speed).all():
        raise ValueError("scoring requires a finite trajectory after a nonzero reference step")
    error = np.abs(speed - reference)
    duration = (len(speed) - 1) * period
    overspeed = max(0.0, float(np.max(np.sign(reference) * speed - abs(reference))))
    overspeed_limit = max(protocol["overspeed_limit_min_rad_s"],
                          protocol["overspeed_limit_fraction"] * abs(reference))
    return {"normalized_tracking_iae": float(trapezoid(error, dx=period)
                                             / (duration * abs(reference))),
            "overspeed_rad_s": overspeed, "overspeed_limit_rad_s": overspeed_limit,
            "overspeed_passed": bool(overspeed <= overspeed_limit),
            "score_samples": len(speed)}


def evaluate_workloads(output, workloads, bandwidth, base, protocol, command, poles, jobs):
    output.mkdir()

    def evaluate(item):
        name, settings = item
        config = base | settings | {"speed_bandwidth_hz": bandwidth}
        report = run_case(output, name, config, command, poles)
        if report["status"] == "completed":
            report.update(score_trajectory(output / name / "trajectory.npz", config, protocol))
        return name, report

    with ThreadPoolExecutor(max_workers=jobs) as pool:
        cases = dict(pool.map(evaluate, workloads.items()))
    eligible = all(case.get("overspeed_passed") and case["solver_flux_audit"]["passed"]
                   for case in cases.values())
    scores = [case["normalized_tracking_iae"] for case in cases.values()
              if case["status"] == "completed"]
    worst = max(scores) if len(scores) == len(cases) else None
    return {"bandwidth_hz": bandwidth, "cases": cases, "eligible": eligible,
            "worst_tracking_iae": worst, "unexpected_errors": sum(
                case["status"] == "error" for case in cases.values()
            )}


def choose_candidate(reports):
    eligible = [report for report in reports if report["eligible"]]
    if not eligible:
        return None
    winner = min(eligible, key=lambda trial: (trial["worst_tracking_iae"], trial["bandwidth_hz"]))
    return winner["bandwidth_hz"]


def tune(output, protocol, base, command, poles, jobs):
    import optuna

    optuna.logging.set_verbosity(optuna.logging.WARNING)
    candidates = protocol["bandwidth_candidates_hz"]
    sampler = optuna.samplers.GridSampler({"bandwidth_hz": candidates}, seed=protocol["seed"])
    study = optuna.create_study(direction="minimize", sampler=sampler)

    def objective(trial):
        bandwidth = trial.suggest_categorical("bandwidth_hz", candidates)
        report = evaluate_workloads(output / f"trial-{trial.number:02}", protocol["training"],
                                    bandwidth, base, protocol, command, poles, jobs)
        trial.set_user_attr("report", report)
        print(f"training/{bandwidth:g}Hz {report['worst_tracking_iae']} "
              f"eligible={report['eligible']}", flush=True)
        if not report["eligible"]:
            raise optuna.TrialPruned()
        return report["worst_tracking_iae"]

    study.optimize(objective, n_trials=len(candidates))
    trials = [{"trial": trial.number, "optuna_state": trial.state.name,
               **trial.user_attrs["report"]} for trial in study.trials]
    if sorted(record["bandwidth_hz"] for record in trials) != sorted(candidates):
        raise RuntimeError("Optuna did not replay the full frozen bandwidth grid")
    return {"trials": trials, "selected_bandwidth_hz": choose_candidate(trials),
            "unexpected_errors": sum(trial["unexpected_errors"] for trial in trials)}


def score_holdout(output, selection, protocol, base, command, poles, jobs):
    baseline = protocol["baseline_bandwidth_hz"]
    selected = selection["selected_bandwidth_hz"]
    workloads = protocol["holdout"]
    comparison = {"baseline": evaluate_workloads(output / "baseline", workloads, baseline, base,
                                                 protocol, command, poles, jobs)}
    comparison["selected"] = (comparison["baseline"] if selected == baseline else
                              evaluate_workloads(output / "selected", workloads, selected, base,
                                                 protocol, command, poles, jobs))
    baseline_report, selected_report = comparison.values()
    per_case = {}
    run_factor = 1 + protocol["maximum_per_case_tracking_regression_fraction"]
    for name in workloads:
        previous, new = baseline_report["cases"][name], selected_report["cases"][name]
        if previous["status"] != "completed" or new["status"] != "completed":
            per_case[name] = {"passed": False}
            continue
        old_error = previous["normalized_tracking_iae"]
        new_error = new["normalized_tracking_iae"]
        added_current = (new["trajectory"]["peak_current_a"]
                         - previous["trajectory"]["peak_current_a"])
        per_case[name] = {"baseline_tracking_iae": old_error, "selected_tracking_iae": new_error,
                          "peak_current_increase_a": added_current, "passed": (
            new_error <= old_error * run_factor
            and added_current <= protocol["maximum_peak_current_increase_a"]
        )}
    before, after = (result["worst_tracking_iae"] for result in comparison.values())
    improvement = (before - after) / before if before and after is not None else None
    passed = (baseline_report["eligible"] and selected_report["eligible"]
              and improvement is not None
              and improvement >= protocol["minimum_worst_case_improvement_fraction"]
              and all(case["passed"] for case in per_case.values()))
    return {"comparison": comparison, "per_case": per_case,
            "worst_case_improvement_fraction": improvement, "passed": passed}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--measured-run", type=Path, required=True)
    parser.add_argument("--guarded-protocol", type=Path, required=True)
    parser.add_argument("--protocol", type=Path, required=True)
    parser.add_argument("--phase", choices=("tune", "holdout"), required=True)
    parser.add_argument("--selection", type=Path)
    parser.add_argument("--jobs", type=int, default=3)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.jobs < 1:
        parser.error("--jobs must be positive")
    if (args.phase == "holdout") != (args.selection is not None):
        parser.error("--selection must be supplied for the holdout phase only")
    protocol = read_json(args.protocol)
    guarded_digest = file_hash(args.guarded_protocol)
    if protocol["guarded_protocol_sha256"] != guarded_digest:
        raise ValueError("the guarded protocol differs from the frozen bandwidth study")
    if version("optuna") != protocol["optuna_version"]:
        raise ValueError("Optuna differs from the frozen bandwidth study")
    guarded = read_json(args.guarded_protocol)
    verify_measured_study(args.measured_run, guarded)
    drive = guarded["drive"]
    base = drive | {"current_limit_a": drive["current_limit_a"]
                    * guarded["reference_current_fraction"]}
    fit, _, poles = validate_fit(args.measured_run / "fit", base)
    baseline = positive(protocol, "baseline_bandwidth_hz")
    candidates = protocol["bandwidth_candidates_hz"]
    if (baseline != base["speed_bandwidth_hz"] or baseline not in candidates
            or len(candidates) != len(set(candidates))
            or any(not math.isfinite(value) or value <= 0 for value in candidates)):
        raise ValueError("the bandwidths must be distinct and positive and include baseline")
    if not protocol["training"] or not protocol["holdout"] or set(
        protocol["training"]
    ) & set(protocol["holdout"]):
        raise ValueError("training and withheld drive workloads need distinct case names")
    identities = {"protocol_sha256": file_hash(args.protocol),
                  "guarded_protocol_sha256": guarded_digest, "model_sha256": fit["model_sha256"],
                  "measured_summary_sha256": file_hash(args.measured_run / "summary.json")}
    command = drive_command(args.measured_run)
    if args.phase == "tune":
        args.output.mkdir(parents=True)
        study = tune(args.output, protocol, base, command, poles, args.jobs)
        write_json(args.output / "selection.json", identities | study)
        if study["selected_bandwidth_hz"] is None or study["unexpected_errors"]:
            raise SystemExit("bandwidth selection has no eligible candidate or an unexpected error")
    else:
        selection = read_json(args.selection)
        selected = selection["selected_bandwidth_hz"]
        trials = selection["trials"]
        if (any(selection.get(key) != value for key, value in identities.items())
                or selection["unexpected_errors"] or selected not in candidates
                or sorted(record["bandwidth_hz"] for record in trials) != sorted(candidates)
                or selected != choose_candidate(trials)):
            raise ValueError("bandwidth selection differs from the frozen training results")
        args.output.mkdir(parents=True)
        result = score_holdout(args.output, selection, protocol, base, command, poles, args.jobs)
        write_json(args.output / "summary.json", identities | {
            "selection_sha256": file_hash(args.selection), "selected_bandwidth_hz": selected,
        } | result)
        print(f"Holdout improvement: {result['worst_case_improvement_fraction']}; "
              f"passed={result['passed']}", flush=True)
        if not result["passed"]:
            raise SystemExit("selected bandwidth did not meet the frozen holdout checks")


if __name__ == "__main__":
    main()

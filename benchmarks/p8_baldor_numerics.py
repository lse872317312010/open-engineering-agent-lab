"""Check control-time convergence and a frozen Baldor parameter grid."""

import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from itertools import product
from pathlib import Path

import numpy as np
from p8_baldor_guarded_study import (
    drive_command,
    read_json,
    run_case,
    verify_measured_study,
    write_json,
)
from p8_fit_external import file_hash
from p8_run_external_drive import validate_fit

SIGNALS = ("speed_rad_s", "current_dq_a", "flux_dq_wb", "torque_nm")


def sample_control_states(path, duration, period, tolerance):
    times = np.arange(round(duration / period) + 1) * period
    if abs(times[-1] - duration) > tolerance:
        raise ValueError("the requested duration must be on the declared control clock")
    with np.load(path, allow_pickle=False) as data:
        saved = data["time_s"]
        if not len(saved) or not np.isfinite(saved).all() or (np.diff(saved) < 0).any():
            raise ValueError("saved trajectory time must be finite and nondecreasing")
        right = np.clip(np.searchsorted(saved, times), 0, len(saved) - 1)
        left = np.maximum(0, right - 1)
        nearest = np.where(np.abs(saved[left] - times) < np.abs(saved[right] - times), left, right)
        if np.any(np.abs(saved[nearest] - times) > tolerance):
            raise ValueError("the trajectory is missing a declared control sample")
        return {name: data[name][nearest] for name in SIGNALS}


def max_difference(left, right):
    return {name: float(np.max(np.abs(left[name] - right[name]))) for name in SIGNALS}


def study_convergence(output, baseline, cfg, guarded, protocol, command, pole_pairs):
    cases = {}
    finest = {}
    limits = protocol["convergence_max_difference"]
    period, tolerance = protocol["control_period_s"], protocol["time_match_tolerance_s"]
    baseline_cases = read_json(baseline / "summary.json")["cases"]["reference_with_margin"]
    for name in protocol["convergence_cases"]:
        case_config = cfg | guarded["drive_cases"][name]
        duration = case_config["duration_s"]
        original = baseline / "reference_with_margin" / name
        initial = baseline_cases[name]
        if read_json(original.with_suffix(".json")) != case_config:
            raise ValueError(f"baseline case configuration differs: {name}")
        original_path = original / "trajectory.npz"
        if (initial["status"] != "completed"
                or file_hash(original_path) != initial["trajectory"]["trajectory_sha256"]):
            raise ValueError(f"baseline trajectory evidence differs: {name}")
        series = {"default": sample_control_states(
            original_path, duration, period, tolerance
        )}
        reports = {"default": initial}
        for index, step in enumerate(protocol["solver_max_steps_s"], start=1):
            label = f"{name}_step_{index}"
            entry = run_case(output, label, case_config | {"solver_max_step_s": step}, command,
                             pole_pairs)
            key = f"step_{index}"
            reports[key] = entry
            if entry["status"] == "completed":
                trajectory = output / label / "trajectory.npz"
                series[key] = sample_control_states(trajectory, duration, period, tolerance)
        last = f"step_{len(protocol['solver_max_steps_s'])}"
        differences = {}
        if last in series:
            finest[name] = series[last]
            differences = {key: max_difference(states, series[last])
                           for key, states in series.items() if key != last}
        compare_passed = (len(series) == len(reports) and bool(differences) and all(
            err[signal] <= limits[signal] for err in differences.values() for signal in SIGNALS
        ))
        impulse_limit = protocol["max_saved_sample_impulse_residual_nm_s"]
        impulse_passed = all(entry["status"] == "completed" and abs(
            entry["trajectory"]["saved_sample_impulse_residual_nm_s"]
        ) <= impulse_limit for entry in reports.values())
        cases[name] = {"runs": reports, "max_difference_vs_finest": differences,
                       "control_samples": len(series["default"]["speed_rad_s"]),
                       "convergence_passed": compare_passed, "impulse_passed": impulse_passed}
        print(f"convergence/{name} comparison={compare_passed} impulse={impulse_passed}",
              flush=True)

    symmetry = {}
    for tag, forward, reverse in (("unloaded", "forward", "reverse"),
                                  ("loaded", "load_forward", "load_reverse")):
        if forward not in finest or reverse not in finest:
            symmetry[tag] = {"passed": False, "differences": None}
            continue
        mirrored = {"speed_rad_s": -finest[reverse]["speed_rad_s"],
                    "torque_nm": -finest[reverse]["torque_nm"],
                    "current_dq_a": finest[reverse]["current_dq_a"].conj(),
                    "flux_dq_wb": finest[reverse]["flux_dq_wb"].conj()}
        deltas = max_difference(finest[forward], mirrored)
        symmetry[tag] = {"differences": deltas, "passed": all(
            value <= protocol["mirror_max_difference_si"] for value in deltas.values()
        )}
    return {"cases": cases, "mirror_symmetry": symmetry, "passed": (
        all(case["convergence_passed"] and case["impulse_passed"] for case in cases.values())
        and all(pair["passed"] for pair in symmetry.values())
    )}


def study_sensitivity(output, cfg, protocol, command, pole_pairs, jobs, *, controller=None):
    factors = protocol["sensitivity_factors"]
    inputs = []
    for workload, settings in protocol["sensitivity_workloads"].items():
        for number, values in enumerate(product(*factors.values()), start=1):
            scale = dict(zip(factors, values, strict=True))
            varied = {key: cfg[key] * multiplier for key, multiplier in scale.items()}
            config = cfg | settings | varied | (controller or {})
            inputs.append((f"{workload}_{number:02}", workload, scale, config))

    def evaluate(item):
        name, workload, scale, values = item
        result = run_case(output, name, values, command, pole_pairs)
        if result["status"] == "completed":
            error = result["trajectory"]["terminal_speed_rad_s"] - values["speed_reference_rad_s"]
            result["terminal_speed_error_rad_s"] = error
        return name, {"workload": workload, "scale": scale, **result}

    cases = {}
    with ThreadPoolExecutor(max_workers=jobs) as pool:
        for name, result in pool.map(evaluate, inputs):
            cases[name] = result
            if len(cases) % 12 == 0:
                counts = Counter(entry["status"] for entry in cases.values())
                print(f"sensitivity {len(cases)}/{len(inputs)} {dict(counts)}", flush=True)
    statuses = Counter(case["status"] for case in cases.values())
    counts = {}
    for workload in protocol["sensitivity_workloads"]:
        group = [case for case in cases.values() if case["workload"] == workload]
        errors = [abs(case["terminal_speed_error_rad_s"]) for case in group
                  if case["status"] == "completed"]
        counts[workload] = {"statuses": dict(Counter(case["status"] for case in group)),
                            "max_absolute_terminal_speed_error_rad_s": max(errors, default=None)}
    return {"cases": cases, "statuses": dict(statuses), "by_workload": counts,
            "all_cases_reported": len(cases) == len(inputs), "unexpected_errors": statuses["error"]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--measured-run", type=Path, required=True)
    parser.add_argument("--guarded-run", type=Path)
    parser.add_argument("--guarded-protocol", type=Path, required=True)
    parser.add_argument("--protocol", type=Path, required=True)
    parser.add_argument("--phase", choices=("convergence", "sensitivity"), required=True)
    parser.add_argument("--jobs", type=int, default=2)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.jobs < 1:
        parser.error("--jobs must be positive")
    protocol = read_json(args.protocol)
    if file_hash(args.guarded_protocol) != protocol["guarded_protocol_sha256"]:
        raise ValueError("guarded protocol differs from the frozen numerical study")
    guarded = read_json(args.guarded_protocol)
    verify_measured_study(args.measured_run, guarded)
    cfg = guarded["drive"] | {"current_limit_a": guarded["drive"]["current_limit_a"]
                             * guarded["reference_current_fraction"]}
    fit, _, pole_pairs = validate_fit(args.measured_run / "fit", cfg)
    command = drive_command(args.measured_run)
    if args.phase == "convergence":
        if args.guarded_run is None:
            parser.error("--guarded-run is required for convergence")
        baseline = read_json(args.guarded_run / "summary.json")
        if (baseline["protocol_sha256"] != file_hash(args.guarded_protocol)
                or baseline["model_sha256"] != fit["model_sha256"]):
            raise ValueError("baseline guarded run does not match protocol and model hashes")
    args.output.mkdir(parents=True)
    if args.phase == "convergence":
        evidence = study_convergence(args.output, args.guarded_run, cfg, guarded,
                                     protocol, command, pole_pairs)
    else:
        evidence = study_sensitivity(args.output, cfg, protocol, command, pole_pairs, args.jobs)
    summary = {"protocol_sha256": file_hash(args.protocol), "phase": args.phase,
               "model_sha256": fit["model_sha256"], **evidence}
    write_json(args.output / "summary.json", summary)
    if evidence.get("passed") is False or evidence.get("unexpected_errors"):
        raise SystemExit("one or more declared numerical checks failed")


if __name__ == "__main__":
    main()

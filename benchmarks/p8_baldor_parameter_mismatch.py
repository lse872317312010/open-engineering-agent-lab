"""Pair old matched-parameter cases with a controller using fixed nominal estimates."""

import argparse
from collections import Counter
from pathlib import Path

from p8_baldor_guarded_study import (
    drive_command,
    read_json,
    verify_measured_study,
    write_json,
)
from p8_baldor_numerics import study_sensitivity
from p8_fit_external import file_hash
from p8_run_external_drive import positive, validate_fit


def compare_cases(output, matched_folder, matched, current, estimates, protocol):
    if set(matched) != set(current):
        raise ValueError("the matched and fixed-estimate studies have different scenario labels")
    comparisons = {}
    for name, new in current.items():
        old = matched[name]
        old_cfg = read_json(matched_folder / f"{name}.json")
        new_cfg = read_json(output / f"{name}.json")
        if new_cfg != (old_cfg | estimates) or new["scale"] != old["scale"]:
            raise ValueError(f"paired plant settings differ for {name}")
        zero_mismatch = all(old_cfg[key.removeprefix("controller_")] == value
                            for key, value in estimates.items())
        record = {"workload": new["workload"], "matched_status": old["status"],
                  "fixed_estimate_status": new["status"], "zero_mismatch": zero_mismatch,
                  "passed": False}
        if old["status"] == new["status"] == "completed":
            old_metrics, new_metrics = old["trajectory"], new["trajectory"]
            added_error = (abs(new["terminal_speed_error_rad_s"])
                           - abs(old["terminal_speed_error_rad_s"]))
            added_current = new_metrics["peak_current_a"] - old_metrics["peak_current_a"]
            limit = protocol["maximum_added_terminal_error_rad_s"][new["workload"]]
            zero_match = None
            if zero_mismatch:
                zero_match = {key: abs(old_metrics[key] - new_metrics[key]) for key in (
                    "terminal_speed_rad_s", "peak_current_a", "peak_torque_nm",
                )}
            passed = (
                old["solver_flux_audit"]["passed"] and new["solver_flux_audit"]["passed"]
                and added_error <= limit
                and added_current <= protocol["maximum_added_peak_current_a"]
                and (zero_match is None or max(zero_match.values())
                     <= protocol["zero_mismatch_max_difference_si"])
            )
            record.update(
                added_terminal_error_rad_s=added_error, added_peak_current_a=added_current,
                maximum_added_terminal_error_rad_s=limit,
                zero_mismatch_signal_differences=zero_match, passed=passed,
            )
        comparisons[name] = record
    programs = {}
    for workload in protocol["maximum_added_terminal_error_rad_s"]:
        group = [case for case in comparisons.values() if case["workload"] == workload]
        measured = [case for case in group if "added_terminal_error_rad_s" in case]
        statuses = Counter(case["fixed_estimate_status"] for case in group)
        programs[workload] = {"cases": len(group), "comparison_passed": sum(
            case["passed"] for case in group
        ), "fixed_estimate_statuses": dict(statuses),
            "maximum_added_terminal_error_rad_s": max((
                case["added_terminal_error_rad_s"] for case in measured
            ), default=None), "maximum_added_peak_current_a": max((
                case["added_peak_current_a"] for case in measured
            ), default=None)}
    return comparisons, programs


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--measured-run", type=Path, required=True)
    parser.add_argument("--matched-run", type=Path, required=True)
    parser.add_argument("--guarded-protocol", type=Path, required=True)
    parser.add_argument("--numerics-protocol", type=Path, required=True)
    parser.add_argument("--protocol", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--jobs", type=int, default=3)
    args = parser.parse_args()
    if args.jobs < 1:
        parser.error("--jobs must be positive")
    protocol, numerics = read_json(args.protocol), read_json(args.numerics_protocol)
    numerics_digest = file_hash(args.numerics_protocol)
    if (numerics_digest != protocol["numerics_protocol_sha256"]
            or file_hash(args.guarded_protocol) != numerics["guarded_protocol_sha256"]):
        raise ValueError("the original sensitivity protocol differs from the frozen replay")
    workloads = set(numerics["sensitivity_workloads"])
    if workloads != set(protocol["maximum_added_terminal_error_rad_s"]):
        raise ValueError("the frozen limits must correspond to each sensitivity workload")
    guarded = read_json(args.guarded_protocol)
    verify_measured_study(args.measured_run, guarded)
    drive = guarded["drive"]
    config = drive | {"current_limit_a": drive["current_limit_a"]
                      * guarded["reference_current_fraction"]}
    fit, _, poles = validate_fit(args.measured_run / "fit", config)
    estimates = {key: positive(protocol, key) for key in (
        "controller_resistance_ohm", "controller_inertia_kg_m2",
    )}
    matched_summary = args.matched_run / "summary.json"
    matched = read_json(matched_summary)
    if (matched["phase"] != "sensitivity" or matched["protocol_sha256"] != numerics_digest
            or matched["model_sha256"] != fit["model_sha256"] or not matched["all_cases_reported"]
            or matched["unexpected_errors"]):
        raise ValueError("matched-parameter sensitivity evidence does not match the replay")
    for name, case in matched["cases"].items():
        folder = args.matched_run / name
        evidence = folder / ("summary.json" if case["status"] == "completed" else "failure.json")
        if (file_hash(evidence) != case["evidence_sha256"] or file_hash(folder.with_suffix(".json"))
                != read_json(evidence)["drive_config_sha256"]):
            raise ValueError(f"matched evidence hashes differ for {name}")
    args.output.mkdir(parents=True)
    fixed = study_sensitivity(args.output, config, numerics, drive_command(args.measured_run),
                              poles, args.jobs, controller=estimates)
    pairs, workload_results = compare_cases(
        args.output, args.matched_run, matched["cases"], fixed["cases"], estimates, protocol,
    )
    passed = all(case["passed"] for case in pairs.values())
    write_json(args.output / "summary.json", {
        "protocol_sha256": file_hash(args.protocol), "numerics_protocol_sha256": numerics_digest,
        "model_sha256": fit["model_sha256"], "matched_summary_sha256": file_hash(matched_summary),
        "fixed_estimates": estimates, "fixed_estimate_cases": fixed["cases"],
        "pairs": pairs, "workloads": workload_results, "passed": passed,
    })
    if not passed:
        raise SystemExit("fixed controller estimates did not meet every frozen numerical limit")


if __name__ == "__main__":
    main()

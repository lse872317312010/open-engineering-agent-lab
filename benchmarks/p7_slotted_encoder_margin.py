"""Replay the 40 mN·m encoder boundary and its half-dwell checks."""

import argparse
import json
from itertools import pairwise
from pathlib import Path

from p7_live_field_loop import write_json
from p7_slotted_start_angle_report import calibrated_offset
from p7_slotted_torque_control_report import compare_half_step
from p7_slotted_torque_disturbance_report import disturbance_protocol, scored_disturbance

BIAS_DEG = {"low": -.014, "high": -.016}


def margin_protocol(scan, name):
    case = disturbance_protocol(scan, "combined")
    case["sensor_mechanical_bias_deg"] = BIAS_DEG[name]
    return case


def bracket(rows, step_checks):
    low, high = rows[1:3]
    if not (all(check["passed"] and check["same_acceptance_verdicts"] for check in step_checks)
            and low["passed"] and high["current_pass"] and high["torque_reverses"]
            and high["mesh_checks_pass"] and high["reference_limit_pass"]
            and high["speed_change_after_load_rad_s"] > 0.
            and not high["outside_angle_samples"]
            and all(a["speed_change_after_load_rad_s"] < b["speed_change_after_load_rad_s"]
                    for a, b in pairwise(rows))):
        return None
    x1, x2 = (abs(row["sensor_bias_deg"]) for row in (low, high))
    y1, y2 = (row["speed_change_after_load_rad_s"] for row in (low, high))
    slope = (y2 - y1) / (x2 - x1)
    return {"underread_min_deg": x1, "underread_max_deg": x2,
            "secant_zero_deg": x1 - y1 / slope, "slope_rad_s_per_deg": slope}


def experiment(args):
    scan = json.loads(args.scan.read_text(encoding="utf-8"))
    zero = calibrated_offset(args.calibration, args.bundle)
    if zero != scan["electrical_zero_rad"]:
        raise ValueError("the static scan and field calibration differ")
    paths = [
        ("light-load", args.disturbance / "light-load", 1),
        ("low", args.runs / "low", 1),
        ("high", args.runs / "high", 1),
        ("combined", args.disturbance / "combined", 1),
        ("low-half", args.runs / "low-half", 2),
        ("high-half", args.runs / "high-half", 2),
    ]
    scores, traces, runs = {}, {}, {}
    baseline = None
    for name, root, substeps in paths:
        bias_name = name.removesuffix("-half")
        case = (margin_protocol(args.scan, bias_name) if bias_name in BIAS_DEG
                else disturbance_protocol(args.scan, bias_name))
        score, signature, trace, run = scored_disturbance(
            name, root, case, args.bundle, args.point, zero, scan["xfemm_sha256"],
            field_substeps=substeps)
        if baseline is None:
            baseline = signature
        if signature != baseline:
            raise ValueError(f"different controller or calibration in {name}")
        scores[name] = dict(score, field_substeps=substeps)
        if bias_name in BIAS_DEG:
            traces[name] = trace
        runs[name] = run
    checks = []
    for name in BIAS_DEG:
        refined = f"{name}-half"
        result = compare_half_step(runs[name], runs[refined])
        result["same_acceptance_verdicts"] = all(
            scores[name][key] == scores[refined][key] for key in (
                "passed", "current_pass", "torque_reverses", "speed_decreases_after_load",
                "mesh_checks_pass", "reference_limit_pass",
            ))
        checks.append(dict(result, name=name))
    rows = list(scores.values())
    result = {
        "protocol": runs["light-load"]["protocol"], "controller_library_sha256": baseline[-1],
        "electrical_zero_rad": zero, "xfemm_sha256": scan["xfemm_sha256"], "cases": rows,
        "step_checks": checks, "bracket": bracket(rows[:4], checks),
    }
    return result, dict(result, traces=traces)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    cli = parser.add_subparsers(dest="action", required=True)
    prepare = cli.add_parser("prepare")
    prepare.add_argument("--scan", type=Path, required=True)
    prepare.add_argument("--case", choices=tuple(BIAS_DEG), required=True)
    prepare.add_argument("--output", type=Path, required=True)
    evaluate = cli.add_parser("evaluate")
    for name in ("scan", "calibration", "disturbance", "runs", "bundle", "point"):
        evaluate.add_argument(f"--{name}", type=Path, required=True)
    evaluate.add_argument("--web-output", type=Path)
    args = parser.parse_args()
    if args.action == "prepare":
        write_json(args.output, margin_protocol(args.scan, args.case))
    else:
        result, page = experiment(args)
        if args.web_output:
            packed = json.dumps(page, ensure_ascii=False, allow_nan=False, separators=(",", ":"))
            args.web_output.write_text(f"window.encoderMargin = {packed};\n", encoding="utf-8")
        print(json.dumps(result, ensure_ascii=False, allow_nan=False, indent=2))


if __name__ == "__main__":
    main()

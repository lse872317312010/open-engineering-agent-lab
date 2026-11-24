"""Screen and replay the load thresholds for equal encoder-error exposures."""

import argparse
import json
import math
from pathlib import Path

from p7_live_field_loop import write_json
from p7_slotted_encoder_timing import PROFILES, timing_protocol
from p7_slotted_start_angle_report import calibrated_offset
from p7_slotted_torque_control_report import matching_prefix
from p7_slotted_torque_disturbance_report import scored_disturbance


def load_label(profile, load_mnm):
    return f"{profile}-{load_mnm}"


def load_protocol(scan, profile, load_mnm):
    case = timing_protocol(scan, profile, match_applied=True)
    case["load_schedule"][-1][1] = load_mnm / 1000
    return case


def screen(scan, archived):
    """Hold the electromagnetic and viscous integrals fixed at the archived load."""
    case = timing_protocol(scan, "early", match_applied=True)
    load_tick, anchor_load_nm = case["load_schedule"][-1]
    post_load_s = (case["control_ticks"] - load_tick) * case["sample_period_s"]
    slope = post_load_s / case["rotor_inertia_kg_m2"]
    profiles = {}
    for name in PROFILES:
        anchor = next(row for row in archived["cases"] if row["name"] == f"{name}-1")
        if anchor["load_nm"] != anchor_load_nm:
            raise ValueError("the screening anchor differs from the frozen reference load")
        baseline = anchor["speed_change_after_load_rad_s"]
        crossing_mnm = 1000 * (anchor_load_nm + baseline / slope)
        lower, upper = math.floor(crossing_mnm), math.ceil(crossing_mnm)
        if lower == upper:
            lower, upper = lower - 1, upper + 1
        profiles[name] = {
            "anchor_speed_rad_s": baseline,
            "crossing_mnm": crossing_mnm,
            "loads_mnm": [lower, upper],
        }
    return {
        "anchor_load_mnm": round(anchor_load_nm * 1000),
        "observation_after_load_s": post_load_s,
        "speed_slope_rad_s_per_nm": -slope,
        "profiles": profiles,
    }


def prepare(args):
    archived = json.loads(args.anchor_report.read_text(encoding="utf-8"))
    plan = screen(args.scan, archived)
    args.output.mkdir(parents=True, exist_ok=True)
    for profile, row in plan["profiles"].items():
        for load in row["loads_mnm"]:
            write_json(args.output / f"{load_label(profile, load)}.json",
                       load_protocol(args.scan, profile, load))
    write_json(args.output / "plan.json", plan)


def load_bracket(lower, upper):
    left_speed = lower["speed_change_after_load_rad_s"]
    right_speed = upper["speed_change_after_load_rad_s"]
    if not left_speed >= 0 > right_speed:
        return None
    left, right = lower["load_mnm"], upper["load_mnm"]
    crossing = left + (right - left) * left_speed / (left_speed - right_speed)
    return {
        "interval_mnm": [left, right],
        "interpolated_crossing_mnm": crossing,
        "endpoints": [lower["name"], upper["name"]],
    }


def experiment(args):
    archived = json.loads(args.anchor_report.read_text(encoding="utf-8"))
    plan = screen(args.scan, archived)
    if plan != json.loads(args.plan.read_text(encoding="utf-8")):
        raise ValueError("the archived screening plan cannot be reproduced")
    scan = json.loads(args.scan.read_text(encoding="utf-8"))
    zero = calibrated_offset(args.calibration, args.bundle)
    digest = scan["xfemm_sha256"]
    if (zero != scan["electrical_zero_rad"] or zero != archived["electrical_zero_rad"]
            or digest != archived["xfemm_sha256"]):
        raise ValueError("the map and archive must use the same field solver and calibration")

    anchor_load = plan["anchor_load_mnm"]
    protocol = load_protocol(args.scan, "early", anchor_load)
    load_tick = protocol["load_schedule"][-1][0]
    baseline = reference_run = None
    traces, scores, prefixes, brackets = {}, {}, {}, {}
    for profile, summary in plan["profiles"].items():
        for load in sorted({anchor_load, *summary["loads_mnm"]}):
            label = load_label(profile, load)
            is_anchor = load == anchor_load
            root = args.anchors / f"{profile}-1" if is_anchor else args.runs / label
            expected = load_protocol(args.scan, profile, load)
            score, signature, trace, run = scored_disturbance(
                label, root, expected, args.bundle, args.point, zero, digest)
            score.pop("sensor_bias_deg")
            if is_anchor:
                original = next(row for row in archived["cases"] if row["name"] == f"{profile}-1")
                if any(value != original[key] for key, value in score.items() if key != "name"):
                    raise ValueError(f"the archived anchor evidence has changed in {label}")
            if baseline is None:
                baseline, reference_run = signature, run
            if baseline != signature or signature[-1] != archived["controller_library_sha256"]:
                raise ValueError(f"solver or controller provenance disagrees in {label}")
            prefixes[label] = matching_prefix(reference_run, run, control_before=load_tick,
                                               gates_before=load_tick)
            predicted = (summary["anchor_speed_rad_s"] + (load - anchor_load) / 1000
                         * plan["speed_slope_rad_s_per_nm"])
            error = score["speed_change_after_load_rad_s"] - predicted
            scores[label] = dict(score, profile=profile, load_mnm=load, archived_anchor=is_anchor,
                                 screened_speed_rad_s=predicted, screen_error_rad_s=error)
            switching = run["switching"]
            traces[label] = dict(trace, v_alpha_v=switching["v_alpha_v"],
                                 v_beta_v=switching["v_beta_v"], phase_currents_a={
                                     axis: switching[f"i_{axis}_a"] for axis in "abc"})
        lower, upper = (scores[load_label(profile, load)] for load in summary["loads_mnm"])
        brackets[profile] = load_bracket(lower, upper)

    separation = None
    if all(brackets.values()):
        early_low, early_high = brackets["early"]["interval_mnm"]
        late_low, late_high = brackets["late"]["interval_mnm"]
        separation = [early_low - late_high, early_high - late_low]
    peaks = [abs(row["screen_error_rad_s"]) for row in scores.values()
             if not row["archived_anchor"]]
    result = {
        "protocol": protocol, "screen": plan, "brackets": brackets,
        "early_minus_late_crossing_range_mnm": separation,
        "maximum_screen_error_rad_s": max(peaks),
        "controller_library_sha256": baseline[-1], "xfemm_sha256": digest,
        "electrical_zero_rad": zero, "shared_prefix": prefixes, "cases": list(scores.values()),
    }
    return result, dict(result, traces=traces)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    prep = commands.add_parser("prepare")
    evaluate = commands.add_parser("evaluate")
    for command in (prep, evaluate):
        command.add_argument("--scan", type=Path, required=True)
        command.add_argument("--anchor-report", type=Path, required=True)
    prep.add_argument("--output", type=Path, required=True)
    for flag in ("calibration", "anchors", "runs", "bundle", "point", "plan"):
        evaluate.add_argument(f"--{flag}", type=Path, required=True)
    evaluate.add_argument("--web-output", type=Path)
    args = parser.parse_args()
    if args.action == "prepare":
        prepare(args)
    else:
        report, page = experiment(args)
        if args.web_output:
            data = json.dumps(page, ensure_ascii=False, allow_nan=False, separators=(",", ":"))
            args.web_output.write_text(f"window.encoderLoad = {data};\n", encoding="utf-8")
        print(json.dumps(report, ensure_ascii=False, allow_nan=False, indent=2))


if __name__ == "__main__":
    main()

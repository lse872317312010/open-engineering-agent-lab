"""Prepare timed encoder underread cases and replay their switched-field evidence."""

import argparse
import json
from bisect import bisect_right
from itertools import pairwise
from pathlib import Path
from statistics import fmean

from p7_live_field_loop import sensor_bias_degrees, write_json
from p7_slotted_start_angle_report import calibrated_offset
from p7_slotted_torque_control_report import compare_half_step, matching_prefix
from p7_slotted_torque_disturbance_report import disturbance_protocol, scored_disturbance

PROFILES = ("early", "late")


def timing_protocol(scan, name, *, match_applied=False):
    case = disturbance_protocol(scan, "light-load")
    load_tick = case["load_schedule"][-1][0]
    case.pop("sensor_mechanical_bias_deg")
    outer = (-.027, -.003) if name == "early" else (-.003, -.027)
    delay = case["duty_delay_samples"]
    shared_tail = delay if match_applied else 0
    if shared_tail > 3:
        raise ValueError("the shared tail cannot be longer than the middle block")
    samples = ([-.015] * load_tick + [outer[0]] * 3 + [-.015] * (3 - shared_tail)
               + [outer[1]] * 3 + [-.015] * shared_tail)
    if len(samples) != case["control_ticks"]:
        raise ValueError("the timing trial needs three three-tick blocks after the load step")
    case["sensor_mechanical_bias_samples_deg"] = samples
    return case


def first_voltage_split(first, second):
    traces = first["switching"], second["switching"]
    starts = [trace["start_s"] for trace in traces]
    boundaries = sorted(set(starts[0] + starts[1] + [traces[0]["end_s"][-1]]))
    for left, right in pairwise(boundaries):
        if right - left <= 1e-12:  # Ignore round-off duplicates at shared edges.
            continue
        middle = (left + right) / 2
        voltages = [tuple(trace[key][bisect_right(times, middle) - 1]
                          for key in ("v_alpha_v", "v_beta_v"))
                    for trace, times in zip(traces, starts, strict=True)]
        if voltages[0] != voltages[1]:
            return left
    raise ValueError("the two sensor timings produced identical switched voltages")


def experiment(args):
    scan = json.loads(args.scan.read_text(encoding="utf-8"))
    zero = calibrated_offset(args.calibration, args.bundle)
    if zero != scan["electrical_zero_rad"]:
        raise ValueError("the static scan and field calibration differ")
    protocols = {name: timing_protocol(args.scan, name, match_applied=args.match_applied)
                 for name in PROFILES}
    profile = {name: sensor_bias_degrees(case) for name, case in protocols.items()}
    if sorted(profile["early"]) != sorted(profile["late"]):
        raise ValueError("the two profiles must use exactly the same bias samples")
    protocol = protocols["early"]
    first_bias = protocol["load_schedule"][-1][0]
    delay = protocol["duty_delay_samples"]
    applied_end = protocol["control_ticks"] - delay
    applied = {name: values[first_bias:applied_end] for name, values in profile.items()}
    if args.match_applied and (
        sorted(applied["early"]) != sorted(applied["late"])
        or profile["early"][applied_end:] != profile["late"][applied_end:]
    ):
        raise ValueError("actuated bias samples must match and the tail must be shared")
    scores, traces, runs = {}, {}, {}
    baseline = None
    for steps in (1, 2):
        for name, expected in protocols.items():
            label = f"{name}-{steps}"
            score, signature, trace, run = scored_disturbance(
                label, args.runs / label, expected, args.bundle, args.point, zero,
                scan["xfemm_sha256"], field_substeps=steps)
            if baseline is None:
                baseline = signature
            if baseline != signature:
                raise ValueError(f"different native controller or field calibration in {label}")
            score.pop("sensor_bias_deg")
            scores[label] = dict(score, field_substeps=steps)
            switching = run["switching"]
            traces[label] = dict(
                trace, v_alpha_v=switching["v_alpha_v"], v_beta_v=switching["v_beta_v"],
                phase_peak_a=[max(abs(a), abs(b), abs(c)) for a, b, c in zip(
                    switching["i_a_a"], switching["i_b_a"], switching["i_c_a"], strict=True)],
            )
            runs[label] = run
    gate = first_bias + delay
    prefixes = {
        str(steps): matching_prefix(runs[f"early-{steps}"], runs[f"late-{steps}"],
                                    control_before=first_bias, gates_before=gate)
        for steps in (1, 2)
    }
    voltage_splits = {str(steps): first_voltage_split(runs[f"early-{steps}"], runs[f"late-{steps}"])
                      for steps in (1, 2)}
    refinements = []
    for name in PROFILES:
        regular, half = f"{name}-1", f"{name}-2"
        result = compare_half_step(runs[regular], runs[half])
        result["same_acceptance_verdicts"] = all(
            scores[regular][key] == scores[half][key] for key in (
                "passed", "current_pass", "torque_reverses", "speed_decreases_after_load",
                "mesh_checks_pass", "reference_limit_pass"))
        refinements.append(dict(result, profile=name))
    differences = {
        str(steps): (scores[f"early-{steps}"]["speed_change_after_load_rad_s"]
                     - scores[f"late-{steps}"]["speed_change_after_load_rad_s"])
        for steps in (1, 2)
    }
    result = {
        "protocol": protocol, "bias_profiles_deg": profile,
        "mean_underread_deg": -fmean(profile["early"]),
        "post_load_mean_underread_deg": -fmean(profile["early"][first_bias:]),
        "post_load_mean_underread_for_applied_commands_deg": {
            name: -fmean(values) for name, values in applied.items()
        },
        "controller_library_sha256": baseline[-1], "electrical_zero_rad": zero,
        "xfemm_sha256": scan["xfemm_sha256"], "cases": list(scores.values()),
        "shared_prefix": prefixes, "step_checks": refinements,
        "first_distinct_voltage_s": voltage_splits,
        "early_minus_late_speed_rad_s": differences,
    }
    if args.match_applied:
        result["matched_applied_samples"] = {
            "first_control_tick": first_bias,
            "end_control_tick_exclusive": applied_end,
            "count": applied_end - first_bias,
            "shared_tail_count": delay,
        }
    return result, dict(result, traces=traces)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    prepare = commands.add_parser("prepare")
    prepare.add_argument("--scan", type=Path, required=True)
    prepare.add_argument("--case", choices=PROFILES, required=True)
    prepare.add_argument("--output", type=Path, required=True)
    evaluate = commands.add_parser("evaluate")
    for arg in ("scan", "calibration", "runs", "bundle", "point"):
        evaluate.add_argument(f"--{arg}", type=Path, required=True)
    evaluate.add_argument("--web-output", type=Path)
    for command in (prepare, evaluate):
        command.add_argument("--match-applied", action="store_true",
                             help="share the bias samples whose PWM output misses the window")
    args = parser.parse_args()
    if args.action == "prepare":
        case = timing_protocol(args.scan, args.case, match_applied=args.match_applied)
        write_json(args.output, case)
    else:
        result, page = experiment(args)
        if args.web_output:
            data = json.dumps(page, ensure_ascii=False, allow_nan=False, separators=(",", ":"))
            args.web_output.write_text(f"window.encoderTiming = {data};\n", encoding="utf-8")
        print(json.dumps(result, ensure_ascii=False, allow_nan=False, indent=2))


if __name__ == "__main__":
    main()

"""Prepare and independently replay the public slotted motor's mapped reverse reference."""

import argparse
import csv
import hashlib
import json
import math
from functools import partial
from pathlib import Path

import numpy as np
from p7_live_field_loop import sensor_bias_degrees, write_json
from p7_live_slotted import MODELS, POLE_PAIRS
from p7_slotted_reversal_report import evaluate, latched, read_point
from p7_slotted_start_angle_report import benchmark_protocol, calibrated_offset
from p7_slotted_torque_boundary import checked_loaded_score
from p7_slotted_torque_reference import ReverseTorqueReference
from scipy.interpolate import RegularGridInterpolator

from oeal.transforms import inverse_clarke, inverse_park

ADAPTED_CDEG = (22, 28)
TARGET_TORQUE_NM = -.12
HOLDOUTS = ((.27, -.76), (.37, -.92))
LIMIT_EDGE = ((.41, -1.), (.42, -1.))


def protocol_from_scan(scan, angle_cdeg):
    static_bytes = scan.read_bytes()
    field = json.loads(static_bytes)["static"]
    angles = sorted(field["angles_deg"])
    currents = sorted(field["q_axis_a"])
    rows = {(row["angle_deg"], row["iq_a"]):
            max(row["working_torque_nm"], row["review_torque_nm"]) for row in field["coarse"]}
    if len(rows) != len(angles) * len(currents) or len(rows) != len(field["coarse"]):
        raise ValueError("the source torque table must have one dual-mesh value per coordinate")
    config = {
        "target_torque_nm": TARGET_TORQUE_NM,
        "mechanical_angles_deg": angles,
        "iq_axis_a": currents,
        "upper_torque_nm": [[rows[angle, iq] for iq in currents] for angle in angles],
        "source_static_sha256": hashlib.sha256(static_bytes).hexdigest(),
    }
    protocol = benchmark_protocol(angle_cdeg / 100)
    ReverseTorqueReference(config, protocol["reference_current_limit_a"])
    return dict(protocol, reverse_torque_map=config)


def interpolator(config):
    return RegularGridInterpolator(
        (config["mechanical_angles_deg"], config["iq_axis_a"]), config["upper_torque_nm"])


def independent_reference(config, table, angle, scheduled):
    angles, currents = config["mechanical_angles_deg"], np.asarray(config["iq_axis_a"])
    if not angles[0] <= angle <= angles[-1]:
        return scheduled, None, "outside_angle"
    cross_section = table(np.column_stack((np.full(currents.size, angle), currents)))
    target = config["target_torque_nm"]
    clipped = float(np.clip(target, cross_section[0], cross_section[-1]))
    high = int(np.clip(np.searchsorted(cross_section, clipped), 1, currents.size - 1))
    low = high - 1
    fraction = (clipped - cross_section[low]) / (cross_section[high] - cross_section[low])
    current = float(currents[low] + fraction * (currents[high] - currents[low]))
    status = "within_map"
    if target < cross_section[0]:
        status = "negative_limit"
    elif target > cross_section[-1]:
        status = "zero_limit"
    return current, clipped, status


def reference_records(directory):
    with (directory / "torque-reference.csv").open(encoding="utf-8", newline="") as stream:
        return list(csv.DictReader(stream))


def replay_reference(directory, case, control, switching):
    config = case["reverse_torque_map"]
    table = interpolator(config)
    scheduled = latched(case["iq_schedule"], np.arange(case["control_ticks"]))
    ticks = np.flatnonzero(scheduled < 0.)
    end_points = np.r_[np.flatnonzero(np.diff(switching["tick"])), len(switching) - 1]
    mechanical = np.r_[case["initial_theta_mechanical_rad"],
                       switching["theta_rad"][end_points[:-1]]]
    angles = np.rad2deg(mechanical + np.deg2rad(sensor_bias_degrees(case)))
    reference = scheduled.copy()
    rows = reference_records(directory)
    for tick, row in zip(ticks, rows, strict=True):
        angle = angles[tick]
        iq, estimate, status = independent_reference(config, table, angle, scheduled[tick])
        numeric = {
            "time_s": control["start_s"][tick], "angle_deg": angle,
            "scheduled_iq_a": scheduled[tick], "iq_reference_a": iq,
            "target_torque_nm": config["target_torque_nm"],
        }
        if estimate is not None:
            numeric["mapped_torque_nm"] = estimate
        if (int(row["tick"]) != tick or row["status"] != status
                or any(not math.isclose(float(row[key]), expected, abs_tol=1e-12, rel_tol=0.)
                       for key, expected in numeric.items())
                or (estimate is None and row["mapped_torque_nm"])):
            raise ValueError(f"independent torque-table command replay differs at tick {tick}")
        reference[tick] = iq
    return reference


def check_static_points(folder, points, config, zero, digest):
    table = interpolator(config)
    checks = []
    for angle, iq in points:
        frame = zero + POLE_PAIRS * math.radians(angle)
        current = inverse_clarke(*inverse_park(0., iq, frame))
        torques = {}
        for grid in MODELS:
            sample = read_point(folder / grid / f"{angle:g}-deg", grid, digest)
            if (sample["relative_mechanical_deg"] != angle
                    or not np.allclose(sample["current_abc_a"], current, atol=1e-12, rtol=0.)):
                raise ValueError(f"unexpected native holdout in {grid} at {angle:g} deg")
            torques[grid] = sample["torque_nm"]
        estimate = float(table([[angle, iq]])[0])
        checks.append({
            "angle_deg": angle, "iq_a": iq, "working_torque_nm": torques["grid0-open"],
            "review_torque_nm": torques["grid1-open"], "map_torque_nm": estimate,
            "map_minus_native_upper_nm": estimate - max(torques.values()),
        })
    return checks


def matching_prefix(fixed, mapped, *, control_before=None, gates_before=None):
    case = fixed["protocol"]
    reverse_tick = case["iq_schedule"][-1][0]
    if control_before is None:
        control_before = reverse_tick
    if gates_before is None:
        gates_before = reverse_tick + case["duty_delay_samples"]
    lengths = {
        "control": control_before,
        "switching": sum(tick < gates_before for tick in fixed["switching"]["tick"]),
        "thermal": gates_before // case["thermal_ticks"],
    }
    for name, length in lengths.items():
        first, second = fixed[name], mapped[name]
        if first.keys() != second.keys() or any(first[key][:length] != second[key][:length]
                                                 for key in first):
            raise ValueError(f"the change reached {name} before its command could take effect")
    return lengths


def compare_half_step(regular, half):
    if regular["protocol"] != half["protocol"]:
        raise ValueError("the dwell refinements must use the same mapped protocol")
    first, second = regular["control"]["iq_end_a"], half["control"]["iq_end_a"]
    max_iq = max(abs(a - b) for a, b in zip(first, second, strict=True))
    torque = abs(regular["metrics"]["final_torque_nm"] - half["metrics"]["final_torque_nm"])
    speed = abs(regular["metrics"]["speed_change_after_load_rad_s"]
                - half["metrics"]["speed_change_after_load_rad_s"])
    return {
        "maximum_sampled_iq_difference_a": max_iq, "final_torque_difference_nm": torque,
        "speed_change_difference_rad_s": speed, "iq_tolerance_a": .03, "torque_tolerance_nm": .001,
        "passed": max_iq <= .03 and torque <= .001,
    }


def replay_experiment(args):
    zero = calibrated_offset(args.calibration, args.bundle)
    scan = json.loads(args.static_scan.read_text(encoding="utf-8"))
    digest = json.loads((args.calibration / "provenance.json").read_text(encoding="utf-8"))
    digest = digest["xfemm_binary_sha256"]
    if scan["electrical_zero_rad"] != zero or scan["xfemm_sha256"] != digest:
        raise ValueError("the scan must match the electrical calibration and native executable")
    paths = [
        ("baseline-19", 19, 1, args.runs / "baseline-19"),
        ("fixed-22", 22, 1, args.fixed / "run-22"),
        ("map-22", 22, 1, args.runs / "map-22"),
        ("fixed-28", 28, 1, args.fixed / "run-28"),
        ("map-28", 28, 1, args.runs / "map-28"),
        ("half-28", 28, 2, args.runs / "half-28"),
    ]
    baseline = None
    traces, all_runs, scores = {}, {}, []
    for name, angle, steps, root in paths:
        mapped = name.startswith(("map-", "half-"))
        replay = partial(replay_reference, root) if mapped else None
        expected = (protocol_from_scan(args.static_scan, angle) if mapped
                    else benchmark_protocol(angle / 100))
        run = evaluate(root, args.bundle, args.point, expected, field_substeps=steps,
                       reference_replay=replay)
        score, signature = checked_loaded_score(root, run, angle, zero, digest)
        if baseline is None:
            baseline = signature
        if signature != baseline:
            raise ValueError(f"{name} used a different C controller or electrical calibration")
        control, field, thermal = run["control"], run["switching"], run["thermal"]
        receipts = reference_records(root) if mapped else []
        reverse_tick = expected["iq_schedule"][-1][0]
        negative_delay = run["metrics"]["time_to_negative_q_s"]
        score.update(
            name=name, substeps=steps, final_reference_a=control["iq_reference_a"][-1],
            max_reference_a=max(abs(value) for value in control["iq_reference_a"]),
            first_reverse_reference_a=control["iq_reference_a"][reverse_tick],
            first_negative_sample_s=(control["start_s"][reverse_tick] + negative_delay
                                     if negative_delay is not None else None),
            voltage_limited_samples=int(sum(control["voltage_limited"])),
            lookup_samples=len(receipts),
            lookup_limited_samples=sum(row["status"].endswith("limit") for row in receipts),
            outside_angle_samples=sum(row["status"] == "outside_angle" for row in receipts),
        )
        current_limit = expected["reference_current_limit_a"]
        score["reference_limit_pass"] = score["max_reference_a"] <= current_limit
        score["passed"] &= score["reference_limit_pass"] and not score["outside_angle_samples"]
        scores.append(score)
        if name != "baseline-19":
            traces[name] = {
                "control_time_s": control["end_s"], "iq_reference_a": control["iq_reference_a"],
                "iq_a": control["iq_end_a"], "field_time_s": field["end_s"],
                "torque_nm": field["torque_nm"], "speed_rad_s": field["speed_rad_s"],
                "angle_rad": field["theta_rad"], "vq_v": run["applied_voltage"]["vq_v"],
                "thermal_time_s": thermal["time_s"], "copper_j": thermal["copper_j"],
            }
        all_runs[name] = run
    config = all_runs["map-22"]["protocol"]["reverse_torque_map"]
    result = {
        "protocol": benchmark_protocol(), "map": config, "electrical_zero_rad": zero,
        "xfemm_sha256": digest, "controller_library_sha256": baseline[-1], "cases": scores,
        "holdouts": check_static_points(args.holdouts, HOLDOUTS, config, zero, digest),
        "limit_edge": check_static_points(args.limit_edge, LIMIT_EDGE, config, zero, digest),
        "prefix": {str(angle): matching_prefix(all_runs[f"fixed-{angle}"], all_runs[f"map-{angle}"])
                   for angle in ADAPTED_CDEG},
        "half_step": compare_half_step(all_runs["map-28"], all_runs["half-28"]),
    }
    return result, dict(result, traces=traces)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    prepare = commands.add_parser("prepare")
    prepare.add_argument("--static-scan", type=Path, required=True)
    prepare.add_argument("--angle-cdeg", type=int, choices=ADAPTED_CDEG, required=True)
    prepare.add_argument("--output", type=Path, required=True)
    report = commands.add_parser("evaluate")
    for name in ("static-scan", "calibration", "fixed", "runs", "bundle", "point", "holdouts",
                 "limit-edge"):
        report.add_argument(f"--{name}", type=Path, required=True)
    report.add_argument("--web-output", type=Path)
    args = parser.parse_args()
    if args.action == "prepare":
        write_json(args.output, protocol_from_scan(args.static_scan, args.angle_cdeg))
    else:
        result, page = replay_experiment(args)
        if args.web_output:
            data = json.dumps(page, ensure_ascii=False, allow_nan=False, separators=(",", ":"))
            args.web_output.write_text(f"window.slottedTorqueControl = {data};\n", encoding="utf-8")
        print(json.dumps(result, ensure_ascii=False, allow_nan=False, indent=2))


if __name__ == "__main__":
    main()

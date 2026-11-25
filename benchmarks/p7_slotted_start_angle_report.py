"""Compare same-controller SPMSM starts and the 1-degree static q-axis torque samples."""

import argparse
import json
import math
from pathlib import Path

import numpy as np
from p7_live_field_loop import sensor_bias_degrees, write_json
from p7_live_slotted import MODELS, POLE_PAIRS, cross_check
from p7_slotted_reversal_report import (
    EXTENSION_TICKS,
    PROTOCOL,
    check_field_angle,
    evaluate,
    logged_sample,
    read_point,
    solve_point,
)

from oeal.foc import average_svpwm
from oeal.transforms import clarke, inverse_clarke, inverse_park

START_DEG = 1.
Q_AXIS_POINTS_A = (0., -.2, -.4, -.6, -.8, -1.)


def benchmark_protocol(angle=0.):
    source = json.loads(PROTOCOL.read_text(encoding="utf-8"))
    return dict(source, control_ticks=EXTENSION_TICKS,
                initial_theta_mechanical_rad=math.radians(angle))


def calibrated_offset(baseline, bundle, *, field_dir="field-start"):
    folder = baseline / field_dir
    check_field_angle(folder, 0.)
    reference = logged_sample(folder)
    cross_check(bundle, reference)
    alpha, beta, _ = clarke(*reference.flux_abc_wb)
    return math.atan2(beta, alpha)


def sweep_points(angle_offset):
    frame = angle_offset + POLE_PAIRS * math.radians(START_DEG)
    for iq in Q_AXIS_POINTS_A:
        phases = inverse_clarke(*inverse_park(0., iq, frame))
        yield f"q{iq:g}a", iq, phases


def solve_sweep(baseline, bundle, xfemm, grid, output):
    for point, iq, phases in sweep_points(calibrated_offset(baseline, bundle)):
        result = solve_point(bundle, xfemm, output / grid / point, START_DEG, phases, grid)
        print(f"{grid}: iq={iq:g} A, torque={result['torque_nm']:.9f} N m", flush=True)


def compare_sweep(directory, angle_offset, xfemm_digest):
    rows = []
    for name, iq, phases in sweep_points(angle_offset):
        torques = {}
        for grid in sorted(MODELS):
            point = read_point(directory / grid / name, grid, xfemm_digest)
            if (point["relative_mechanical_deg"] != START_DEG
                    or not np.allclose(point["current_abc_a"], phases, atol=1e-12, rtol=0.)):
                raise ValueError(f"excitation differs from the frozen sample in {grid}/{name}")
            torques[grid] = point["torque_nm"]
        rows.append({"iq_a": iq, "working_torque_nm": torques["grid0-open"],
                     "review_torque_nm": torques["grid1-open"]})
    return {
        "id_a": 0., "angle_deg": START_DEG, "rows": rows,
        "maximum_mesh_delta_nm": max(abs(row["working_torque_nm"] - row["review_torque_nm"])
                                     for row in rows),
    }


def controller_digest(run):
    build = json.loads((run / "controller-build.json").read_text(encoding="utf-8"))
    return build["library_sha256"]


def preload_replay(run, angle_offset):
    case = run["protocol"]
    bus = case["dc_bus_v"]
    initial_vq = POLE_PAIRS * case["initial_speed_rad_s"] * case["commissioned_flux"]["pm_wb"]
    sensed_angle = case["initial_theta_mechanical_rad"] + math.radians(sensor_bias_degrees(case)[0])
    frame = angle_offset + POLE_PAIRS * sensed_angle
    _, _, duties = average_svpwm(*inverse_park(0., initial_vq, frame), bus)
    if not np.allclose(duties, run["summary"]["initial_pwm_duties"], atol=1e-15, rtol=0.):
        raise ValueError("PWM preload does not match the controller's starting frame")
    trace = run["switching"]
    first = np.asarray(trace["tick"]) == 0
    dt = np.asarray(trace["dwell_s"])[first]
    ordered = np.column_stack((trace["v_alpha_v"], trace["v_beta_v"]))[first]
    observed = dt @ ordered / case["sample_period_s"]
    _, _, at_zero = average_svpwm(*inverse_park(0., initial_vq, angle_offset), bus)
    expected = clarke(*(bus * duty for duty in duties))[:2]
    zero = clarke(*(bus * duty for duty in at_zero))[:2]
    return {
        "actual_frame_error_v": float(np.max(np.abs(observed - expected))),
        "zero_frame_error_v": float(np.max(np.abs(observed - zero))),
    }


def phase_summary(data):
    summary = data["summary"]
    checks = summary["checks"]
    scores = data["metrics"]
    reverse_tick = data["protocol"]["iq_schedule"][-1][0]
    trace = data["switching"]
    negative_trace = [torque for tick, iq, torque in zip(trace["tick"], trace["iq_a"],
                                                        trace["torque_nm"], strict=True)
                      if tick >= reverse_tick and iq < 0.]
    return {
        "initial_angle_deg": math.degrees(data["protocol"]["initial_theta_mechanical_rad"]),
        "final_angle_deg": math.degrees(summary["final_theta_rad"]),
        "initial_torque_nm": data["initial"]["torque_nm"],
        "final_torque_nm": scores["final_torque_nm"], "final_current_a": scores["final_current_a"],
        "minimum_torque_with_negative_q_nm": min(negative_trace, default=None),
        "final_error_a": scores["final_error_a"],
        "negative_tracking_samples": scores["negative_tracking_samples"],
        "speed_change_after_load_rad_s": scores["speed_change_after_load_rad_s"],
        "phase_peak_a": scores["phase_peak_a"], "pwm_delay_error_v": scores["pwm_delay_error_v"],
        "mesh_checks_pass": checks["refined_flux"] and checks["refined_torque"],
        "mesh_flux_delta_pu": scores["final_mesh_flux_relative_difference"],
        "mesh_torque_delta_nm": scores["final_mesh_torque_absolute_difference_nm"],
        "current_pass": checks["q_current_reverses"] and all(scores["checks"][key] for key in (
            "pwm_command_delay", "phase_peak", "negative_tracking_tail")),
        "torque_reverses": checks["torque_reverses"],
        "speed_decreases_after_load": scores["checks"]["mechanical_response_after_load"],
        "thermal_steps": summary["thermal_steps"],
        "total_copper_energy_j": scores["total_copper_energy_j"],
        "passed": scores["passed"],
    }


def compare(baseline, offset, bundle, point, sweep):
    original = evaluate(baseline, bundle, point, benchmark_protocol())
    moved = evaluate(offset, bundle, point, benchmark_protocol(START_DEG))
    if (original["summary"]["controller"] != moved["summary"]["controller"]
            or controller_digest(baseline) != controller_digest(offset)
            or original["summary"]["pyleecan_femm_cross_check"]
            != moved["summary"]["pyleecan_femm_cross_check"]):
        raise ValueError("the gains, compiled controller and FEMM zero validation must match")
    angle_offset = calibrated_offset(baseline, bundle)
    digest = original["static_point"]["xfemm_sha256"]
    result = {
        "electrical_zero_rad": angle_offset,
        "controller_library_sha256": controller_digest(baseline),
        "runs": [phase_summary(original), phase_summary(moved)],
        "one_degree_preload_replay": preload_replay(moved, angle_offset),
        "maximum_sampled_q_difference_a": max(abs(first - second) for first, second in zip(
            original["control"]["iq_end_a"], moved["control"]["iq_end_a"], strict=True)),
        "static_q_samples": compare_sweep(sweep, angle_offset, digest),
    }
    return result, {"result": result, "baseline": original, "offset": moved}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    protocol = commands.add_parser("prepare")
    protocol.add_argument("--output", type=Path, required=True)
    sweep = commands.add_parser("sweep")
    sweep.add_argument("--baseline", type=Path, required=True)
    sweep.add_argument("--bundle", type=Path, required=True)
    sweep.add_argument("--xfemm", type=Path, required=True)
    sweep.add_argument("--output", type=Path, required=True)
    sweep.add_argument("--grid", choices=tuple(MODELS), required=True)
    report = commands.add_parser("evaluate")
    report.add_argument("--baseline", type=Path, required=True)
    report.add_argument("--offset", type=Path, required=True)
    report.add_argument("--bundle", type=Path, required=True)
    report.add_argument("--point", type=Path, required=True)
    report.add_argument("--sweep", type=Path, required=True)
    report.add_argument("--web-output", type=Path)
    args = parser.parse_args()
    if args.action == "prepare":
        write_json(args.output, benchmark_protocol(START_DEG))
    elif args.action == "sweep":
        solve_sweep(args.baseline, args.bundle, args.xfemm, args.grid, args.output)
    else:
        result, data = compare(args.baseline, args.offset, args.bundle, args.point, args.sweep)
        if args.web_output:
            args.web_output.write_text("window.slottedStartAngle = " +
                                       json.dumps(data, ensure_ascii=False, allow_nan=False,
                                                  separators=(",", ":")) + ";\n", encoding="utf-8")
        print(json.dumps(result, ensure_ascii=False, allow_nan=False, indent=2))


if __name__ == "__main__":
    main()

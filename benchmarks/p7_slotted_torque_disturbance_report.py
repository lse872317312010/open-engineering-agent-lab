"""Freeze and replay the public slotted motor's sensor and load disturbances."""

import argparse
import json
from functools import partial
from pathlib import Path

import numpy as np
from p7_export_parameter_curves import load_csv
from p7_live_field_loop import sensor_bias_degrees, write_json
from p7_live_slotted import POLE_PAIRS
from p7_slotted_reversal_report import evaluate
from p7_slotted_start_angle_report import calibrated_offset
from p7_slotted_torque_boundary import checked_loaded_score
from p7_slotted_torque_control_report import (
    matching_prefix,
    protocol_from_scan,
    reference_records,
    replay_reference,
)

from oeal.foc import average_svpwm
from oeal.transforms import clarke, inverse_park

ANGLE_CDEG = 28
CASES = {
    "angle-bias": (-.03, .05, -.12),
    "light-load": (0., .04, -.12),
    "combined": (-.03, .04, -.12),
    "reserve": (-.03, .04, -.14),
}


def disturbance_protocol(scan, name):
    case = protocol_from_scan(scan, ANGLE_CDEG)
    if name == "nominal":
        return case
    bias, load, target = CASES[name]
    case["sensor_mechanical_bias_deg"] = bias
    case["load_schedule"][-1][1] = load
    case["reverse_torque_map"]["target_torque_nm"] = target
    return case


def check_sensor_frame(root, run, zero):
    case, ctrl, trace = run["protocol"], run["control"], run["switching"]
    angle_bias = np.deg2rad(sensor_bias_degrees(case))
    end_ticks = np.r_[np.flatnonzero(np.diff(trace["tick"])), len(trace["tick"]) - 1]
    prior = end_ticks[:-1]
    real = np.r_[case["initial_theta_mechanical_rad"], np.asarray(trace["theta_rad"])[prior]]
    read = real + angle_bias
    electrical = zero + POLE_PAIRS * read
    phase = [np.r_[0., np.asarray(trace[f"i_{axis}_a"])[prior]] for axis in "abc"]
    alpha, beta = np.asarray([clarke(*sample)[:2] for sample in zip(*phase, strict=True)]).T
    cosine, sine = np.cos(electrical), np.sin(electrical)
    dq = np.column_stack((cosine * alpha + sine * beta, -sine * alpha + cosine * beta))
    ctrl_dq = np.column_stack((ctrl["id_start_a"], ctrl["iq_start_a"]))
    duty = [average_svpwm(*inverse_park(vd, vq, angle), case["dc_bus_v"])[2]
            for vd, vq, angle in zip(ctrl["vd_command_v"], ctrl["vq_command_v"],
                                     electrical, strict=True)]
    reported_duties = np.column_stack([ctrl[f"duty_{axis}"] for axis in "abc"])
    speed_e = POLE_PAIRS * np.r_[case["initial_speed_rad_s"],
                               np.asarray(trace["speed_rad_s"])[prior]]
    flux = case["commissioned_flux"]
    fd = -speed_e * flux["lq_h"] * dq[:, 1]
    fq = speed_e * (flux["pm_wb"] + flux["ld_h"] * dq[:, 0])
    dq_error = float(np.max(np.abs(dq - ctrl_dq)))
    duty_error = float(np.max(np.abs(np.asarray(duty) - reported_duties)))
    feedforward_error = float(np.max(np.abs(
        np.column_stack((fd, fq))
        - np.column_stack((ctrl["feedforward_d_v"], ctrl["feedforward_q_v"])))))
    if max(dq_error, duty_error, feedforward_error) > 1e-12:
        raise ValueError(f"controller feedback or PWM differs from the sensor frame in {root}")

    log = any(key in case for key in (
        "sensor_mechanical_bias_deg", "sensor_mechanical_bias_samples_deg"))
    if log:
        sensor = load_csv(root / "sensor-angle.csv")
        for column, values in {
            "tick": ctrl["tick"], "time_s": ctrl["start_s"],
            "true_mechanical_deg": np.rad2deg(real),
            "read_mechanical_deg": np.rad2deg(read), "read_electrical_rad": electrical,
            "id_read_a": dq[:, 0], "iq_read_a": dq[:, 1],
        }.items():
            if not np.allclose(sensor[column], values, atol=1e-12, rtol=0.):
                raise ValueError(f"sensor-angle {column} fails independent replay in {root}")
    return {
        "recorded_angle_samples": len(real) if log else 0,
        "current_error_a": dq_error, "duty_error": duty_error,
        "feedforward_error_v": feedforward_error,
    }, np.rad2deg(read).tolist()


def speed_budget(run):
    """Integrate the three mechanical terms over the logged post-load dwell steps."""
    case, trace = run["protocol"], run["switching"]
    tick = case["load_schedule"][-1][0]
    selected = np.asarray(trace["tick"]) >= tick
    time = np.asarray(trace["dwell_s"])[selected]
    torque = np.asarray(trace["torque_nm"])
    speed = np.asarray(trace["speed_rad_s"])
    mean_torque = .5 * (torque + np.r_[run["initial"]["torque_nm"], torque[:-1]])
    mean_speed = .5 * (speed + np.r_[case["initial_speed_rad_s"], speed[:-1]])
    division = case["rotor_inertia_kg_m2"]
    contributions = {
        "electromagnetic_rad_s": float(time @ mean_torque[selected] / division),
        "load_rad_s": float(-(time @ np.asarray(trace["load_nm"])[selected]) / division),
        "friction_rad_s": float(-(time @ mean_speed[selected])
                                * case["viscous_damping_nm_per_rad_s"] / division),
    }
    observed = run["metrics"]["speed_change_after_load_rad_s"]
    residual = observed - sum(contributions.values())
    if abs(residual) > len(time) * case["speed_residual_tolerance_rad_s"]:
        raise ValueError("post-load speed change does not match the signed torque integral")
    return dict(contributions, observed_rad_s=observed, residual_rad_s=residual)


def scored_disturbance(name, root, expected, bundle, point, zero, digest, *, field_substeps=1):
    run = evaluate(root, bundle, point, expected, field_substeps=field_substeps,
                   reference_replay=partial(replay_reference, root))
    score, signature = checked_loaded_score(root, run, ANGLE_CDEG, zero, digest)
    sensor, angle_readings = check_sensor_frame(root, run, zero)
    ctrl, field, thermal = run["control"], run["switching"], run["thermal"]
    refs = reference_records(root)
    score.update(
        name=name, sensor_bias_deg=expected.get("sensor_mechanical_bias_deg", 0.),
        target_torque_nm=expected["reverse_torque_map"]["target_torque_nm"],
        load_nm=expected["load_schedule"][-1][1],
        final_reference_a=ctrl["iq_reference_a"][-1],
        maximum_reference_a=max(abs(value) for value in ctrl["iq_reference_a"]),
        lookup_limited_samples=sum(row["status"].endswith("limit") for row in refs),
        outside_angle_samples=sum(row["status"] == "outside_angle" for row in refs),
        voltage_limited_samples=int(sum(ctrl["voltage_limited"])),
    )
    score["reference_limit_pass"] = score["maximum_reference_a"] <= expected[
        "reference_current_limit_a"]
    score["passed"] &= score["reference_limit_pass"] and not score["outside_angle_samples"]
    score = dict(score, sensor=sensor, speed_budget=speed_budget(run))
    trace = {
        "control_end_s": ctrl["end_s"], "iq_a": ctrl["iq_end_a"],
        "iq_reference_a": ctrl["iq_reference_a"], "field_end_s": field["end_s"],
        "torque_nm": field["torque_nm"], "speed_rad_s": field["speed_rad_s"],
        "theta_rad": field["theta_rad"], "read_mechanical_deg": angle_readings,
        "id_a": field["id_a"],
        "thermal_end_s": thermal["time_s"], "copper_j": thermal["copper_j"],
    }
    return score, signature, trace, run


def experiment(args):
    zero = calibrated_offset(args.calibration, args.bundle)
    scan = json.loads(args.static_scan.read_text(encoding="utf-8"))
    digest = scan["xfemm_sha256"]
    if zero != scan["electrical_zero_rad"]:
        raise ValueError("the scan does not use the archived electrical calibration")
    roots = {"nominal": args.nominal, **{name: args.runs / name for name in CASES}}
    baseline = None
    cases, traces, loaded = {}, {}, {}
    for name, root in roots.items():
        expected = disturbance_protocol(args.static_scan, name)
        score, signature, trace, run = scored_disturbance(
            name, root, expected, args.bundle, args.point, zero, digest)
        if baseline is None:
            baseline = signature
        if signature != baseline:
            raise ValueError(f"{name} used different controller or calibration parameters")
        cases[name] = score
        traces[name] = trace
        loaded[name] = run

    protocol = loaded["nominal"]["protocol"]
    load_tick = protocol["load_schedule"][-1][0]
    speed = {key: case["speed_change_after_load_rad_s"] for key, case in cases.items()}
    nominal, angle, light, combined = (speed[name] for name in (
        "nominal", "angle-bias", "light-load", "combined"))
    after = (protocol["control_ticks"] - load_tick) * protocol["sample_period_s"]
    impulse_delta = (cases["nominal"]["load_nm"] - cases["light-load"]["load_nm"]) * after
    result = {
        "protocol": protocol, "controller_library_sha256": baseline[-1],
        "electrical_zero_rad": zero, "xfemm_sha256": digest,
        "cases": list(cases.values()),
        "interaction": {
            "angle_effect_rad_s": angle - nominal, "lighter_load_effect_rad_s": light - nominal,
            "load_only_prediction_rad_s": impulse_delta / protocol["rotor_inertia_kg_m2"],
            "additive_prediction_rad_s": angle + light - nominal,
            "combined_observed_rad_s": combined,
            "interaction_rad_s": combined - angle - light + nominal,
        },
        "prefix": {
            "light_load": matching_prefix(loaded["nominal"], loaded["light-load"],
                                          control_before=load_tick, gates_before=load_tick),
            "combined_load": matching_prefix(loaded["angle-bias"], loaded["combined"],
                                             control_before=load_tick, gates_before=load_tick),
            "reserve": matching_prefix(loaded["combined"], loaded["reserve"]),
        },
    }
    return result, dict(result, traces=traces)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    prepare = commands.add_parser("prepare")
    prepare.add_argument("--static-scan", type=Path, required=True)
    prepare.add_argument("--case", choices=tuple(CASES), required=True)
    prepare.add_argument("--output", type=Path, required=True)
    report = commands.add_parser("evaluate")
    for name in ("static-scan", "calibration", "nominal", "runs", "bundle", "point"):
        report.add_argument(f"--{name}", type=Path, required=True)
    report.add_argument("--web-output", type=Path)
    args = parser.parse_args()
    if args.action == "prepare":
        write_json(args.output, disturbance_protocol(args.static_scan, args.case))
        return
    result, page = experiment(args)
    if args.web_output:
        data = json.dumps(page, ensure_ascii=False, allow_nan=False, separators=(",", ":"))
        args.web_output.write_text(f"window.slottedTorqueDisturbance = {data};\n", encoding="utf-8")
    print(json.dumps(result, ensure_ascii=False, allow_nan=False, indent=2))


if __name__ == "__main__":
    main()

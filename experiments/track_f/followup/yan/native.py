"""Synthetic native FOC interface checks. No controller or inertial estimate for the rig."""

import csv
import hashlib
import json
import math
from dataclasses import asdict, replace
from pathlib import Path

import numpy as np
from scipy.linalg import expm

from experiments.track_f.yan.model import current_pair
from oeal.foc import FOCConfig, simulate_foc
from oeal.foc_io import COLUMNS
from oeal.metrics import current_step_metrics
from oeal.models import MotorParameters, PMSMState, electromagnetic_torque
from oeal.studies import stream

ROOT = Path(__file__).resolve().parents[4]


def _fixture(spec):
    files = {}
    for name, digest in spec["source_sha256"].items():
        blob = (ROOT / name).read_bytes()
        if hashlib.sha256(blob).hexdigest() != digest:
            raise ValueError(f"changed OEAL fixture {name}")
        files[name] = blob
    return FOCConfig(**json.loads(files["examples/foc_step.json"])["control"])


def _intervals(samples, m, c, speed):
    """One-step independent check from centered duties at the initial shaft speed.

    The matrix exponential never advances the simulation. Each comparison
    starts from the recorded initial state of the actual OEAL interval.
    """
    s = samples[:-1]
    pole = m.pole_pairs
    r, lq, ld = m.stator_resistance_ohm, m.q_inductance_h, m.d_inductance_h
    omega = pole * speed
    a, b, d = (s[:, 7:10] * c.vdc_v).T
    alpha, beta = (2 * a - b - d) / 3, (b - d) / math.sqrt(3)
    cos, sin = np.cos(pole * s[:, 4]), np.sin(pole * s[:, 4])
    vd, vq = alpha * cos + beta * sin, beta * cos - alpha * sin
    duty_error = np.hypot(vd - s[:, 5], vq - s[:, 6])
    z = np.column_stack((s[:, 1:3], vd, vq, np.ones(len(s))))
    # z = [id, iq, vd, vq, 1]. A stationary alpha-beta hold rotates in dq.
    matrix = np.array(
        [
            [-r / ld, omega * lq / ld, 1 / ld, 0, 0],
            [-omega * ld / lq, -r / lq, 0, 1 / lq, -omega * m.flux_linkage_wb / lq],
            [0, 0, 0, omega, 0],
            [0, 0, -omega, 0, 0],
            [0, 0, 0, 0, 0],
        ]
    )
    step = expm(matrix * c.control_period_s)[:2].T
    observed = samples[1:, 1:3]
    residual = z @ step - observed
    # Two negative controls. Pretend the previous duty was applied, or
    # hold the rotating dq components fixed throughout the interval.
    previous = z.copy()
    old_a, old_b = alpha[:-1], beta[:-1]
    previous[1:, 2] = old_a * cos[1:] + old_b * sin[1:]
    previous[1:, 3] = old_b * cos[1:] - old_a * sin[1:]
    previous_error = np.linalg.norm(previous @ step - observed, axis=1)
    previous_error[0] = 0  # no earlier command at k=0
    matrix[2:4, :] = 0
    wrong_dq = z @ expm(matrix * c.control_period_s)[:2].T
    return residual, previous_error, np.linalg.norm(wrong_dq - observed, axis=1), duty_error


def _cases(spec, data, fits, fixture):
    base = _fixture(fixture)
    # 600 rpm is an identification speed. Pairing it with rated current is
    # a deliberately synthetic speed sensitivity, not a reported operating point.
    for i, rpm, amp in (
        (1, spec["table1"][0]["rated_rpm"], data["motors"][0]["rated_a"]),
        (1, data["motor1_identification"]["speed_rpm"], data["motors"][0]["rated_a"]),
        (2, 0, data["motors"][1]["approx_common_iq_support_a"][1]),
    ):
        table = spec["table1"][i - 1]
        for name in ("identified", "nominal"):
            f = fits[i, name]
            for scheme in (3, 1, 2):
                x, q = current_pair(f.scheme(scheme), amp)
                m = MotorParameters(
                    table["nominal_r_ohm"],
                    f.ld,
                    f.lq(q),
                    f.flux(q),
                    f.p,
                    fixture["lock_inertia_kg_m2"],
                )
                c = replace(
                    base,
                    control_period_s=data["rig_sample_s"],
                    vdc_v=table["dc_link_v"],
                    current_limit_a=f.limit,
                    id_reference_a=x,
                    iq_reference_a=q,
                    step_time_s=0 if i == 1 else base.step_time_s,
                )
                initial = PMSMState(x, q, rpm * math.pi / 30) if i == 1 else PMSMState()
                yield i, scheme, m, c, initial


def _case(writer, number, i, scheme, m, c, initial):
    s = simulate_foc(m, c, initial_state=initial).samples
    raw = stream(COLUMNS, s, "control_ticks_and_endpoint")
    speed = initial.mechanical_speed_rad_s
    residual, previous, frame, duty = _intervals(s, m, c, speed)
    stats = current_step_metrics(s, c.step_time_s, c.iq_reference_a, c.vdc_v / math.sqrt(3))
    # FOCTrace repeats the final command fields at the endpoint. Write
    # residuals against the interval *ending* at the timestamp, zero at t=0.
    for k, row in enumerate(raw["samples"]):
        state = PMSMState(*row[1:5])
        errors = (*residual[k - 1], previous[k - 1], frame[k - 1]) if k else (0, 0, 0, 0)
        writer.writerow((number, k, *row, electromagnetic_torque(state, m), *errors))
    return {
        "case_id": number,
        "motor": i,
        "scheme": scheme,
        "ld_h": m.d_inductance_h,
        "lq_h": m.q_inductance_h,
        "flux_wb": m.flux_linkage_wb,
        "resistance_ohm": m.stator_resistance_ohm,
        "pole_pairs": m.pole_pairs,
        "initial_speed_rad_s": speed,
        "id_target_a": c.id_reference_a,
        "iq_target_a": c.iq_reference_a,
        "step_time_s": c.step_time_s,
        "dc_link_v": c.vdc_v,
        "current_limit_a": c.current_limit_a,
        "ticks": len(s) - 1,
        "saturated_ticks": int(s[:-1, 12].sum()),
        "saturation_s": stats["saturation_duration_s"],
        "voltage_violations": stats["voltage_violation_count"],
        "max_speed_drift_rad_s": float(max(abs(s[:, 3] - speed))),
        "max_reconstruction_v": float(max(duty)),
        "max_residual_a": float(max(np.linalg.norm(residual, axis=1))),
        "max_wrong_tick_a": float(max(previous[1:])),
        "max_wrong_frame_a": float(max(frame)),
        "max_motion_a": float(max(np.linalg.norm(s[:, 1:3] - s[0, 1:3], axis=1))),
        "final_error_a": math.hypot(s[-1, 1] - c.id_reference_a, s[-1, 2] - c.iq_reference_a),
    }, raw["units"]


def run_native(spec, data, fits, output):
    fixture = spec["native_fixture"]
    name = "native_foc.csv"
    configs = {}
    with (output / name).open("x", encoding="utf8", newline="") as file:
        writer = csv.writer(file, lineterminator="\n")
        writer.writerow(
            (
                "case_id",
                "tick",
                *COLUMNS,
                "torque_nm",
                "d_residual_a",
                "q_residual_a",
                "wrong_tick_error_a",
                "wrong_frame_error_a",
            )
        )
        results = []
        for number, case in enumerate(_cases(spec, data, fits, fixture), 1):
            row, units = _case(writer, number, *case)
            results.append(row)
            _, _, motor, control, initial = case
            configs[str(number)] = {
                "model": asdict(motor),
                "control": asdict(control),
                "initial_state": asdict(initial),
                "load_torque_nm": 0.0,
            }
    with (output / "native_configs.json").open("x", encoding="utf8") as file:
        json.dump(configs, file, indent=2, allow_nan=False)
        file.write("\n")
    with (output / "native_cases.csv").open("x", encoding="utf8", newline="") as file:
        cases = csv.DictWriter(file, fieldnames=results[0], lineterminator="\n")
        cases.writeheader()
        cases.writerows(results)
    metrics = {
        "native_cases": len(results),
        "native_intervals": sum(r["ticks"] for r in results),
        "native_max_residual_a": max(r["max_residual_a"] for r in results),
        "native_max_speed_drift_rad_s": max(r["max_speed_drift_rad_s"] for r in results),
        "native_max_reconstruction_v": max(r["max_reconstruction_v"] for r in results),
        "native_min_wrong_tick_peak_a": min(r["max_wrong_tick_a"] for r in results),
        "native_min_rotating_wrong_frame_peak_a": min(
            r["max_wrong_frame_a"] for r in results if r["motor"] == 1
        ),
    }
    for k, key in (
        (0, "rated_identified"),
        (3, "rated_nominal"),
        (6, "lower_speed"),
        (12, "locked"),
    ):
        metrics["native_" + key + "_s3_saturated_ticks"] = results[k]["saturated_ticks"]
        metrics["native_" + key + "_s3_final_error_a"] = results[k]["final_error_a"]
    checks = {
        "native_current_progression": all(r["max_motion_a"] > 0.01 for r in results),
        "native_voltage_limits": all(r["voltage_violations"] == 0 for r in results),
        "native_duty_reconstruction": metrics["native_max_reconstruction_v"] < 1e-9,
        "native_hold_residual": metrics["native_max_residual_a"] < 1e-9,
        "native_fixture_drift": metrics["native_max_speed_drift_rad_s"] < 1e-8,
        "native_wrong_frame_control": metrics["native_min_rotating_wrong_frame_peak_a"] > 1e-3,
        "native_wrong_tick_control": metrics["native_min_wrong_tick_peak_a"] > 1e-3,
    }
    fields = {
        "native_trace": name,
        "native_config_file": "native_configs.json",
        "native_cases_file": "native_cases.csv",
        "native_units": {
            "case_id": "index",
            "tick": "index",
            **dict(zip(COLUMNS, units, strict=True)),
            "torque_nm": "N m",
            "d_residual_a": "A",
            "q_residual_a": "A",
            "wrong_tick_error_a": "A",
            "wrong_frame_error_a": "A",
        },
        "native_scope": "Synthetic OEAL FOC with locked-rotor fixture inertia, speed nearly "
        "fixed and magnetic parameters frozen at each current reference. No rig PI or "
        "mechanical identification. Native torque is local to that frozen point.",
    }
    return metrics, checks, fields

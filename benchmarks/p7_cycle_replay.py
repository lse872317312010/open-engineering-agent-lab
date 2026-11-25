"""Reconstruct governor inputs from the plant clock and check commands with a linear program."""

import csv
import json
import math

import numpy as np
from p7_cycle_envelope import AXIS, PHASE_PAIRS, CycleEnvelope
from p7_local_field_table import sha
from scipy.optimize import linprog

from oeal.transforms import inverse_clarke, inverse_park


def replay(root, path, case, control, field):
    env = CycleEnvelope(json.loads(path.read_text()))
    if json.loads((root / "summary.json").read_text())["cycle_envelope_sha256"] != sha(path):
        raise ValueError("reference table hash mismatch")
    with (root / "envelope-command.csv").open() as stream:
        commands = {int(row["tick"]): row for row in csv.DictReader(stream)}
    target = case["reverse_torque_map"]["target_torque_nm"]
    initial_theta = case["initial_theta_mechanical_rad"]
    initial_speed = case["initial_speed_rad_s"]
    end = np.r_[np.flatnonzero(np.diff(field["tick"])), len(field) - 1]
    scheduled = np.repeat(float(case["iq_schedule"][0][1]), len(control))
    for tick, value in case["iq_schedule"]:
        scheduled[tick:] = value
    if set(commands) != set(np.flatnonzero(scheduled < 0)):
        raise ValueError("incomplete torque command clock")
    reference = scheduled.copy()
    for i, row in commands.items():
        omega = initial_speed if i == 0 else field["speed_rad_s"][end[i - 1]]
        theta = initial_theta if i == 0 else field["theta_rad"][end[i - 1]]
        angle = math.degrees(theta) + case["sensor_mechanical_bias_samples_deg"][i]
        resistance = control["resistance_ohm"][i]
        if not np.allclose(
            [angle, omega, resistance],
            [float(row[k]) for k in ("read_deg", "speed_rad_s", "resistance_ohm")],
            atol=1e-11,
            rtol=0,
        ):
            raise ValueError("governor inputs differ from sampled mechanical or thermal state")
        mode = case.get("cycle_allocator", "static")
        if mode != "static":
            current_static = env.command(
                angle,
                target,
                omega,
                case["dc_bus_v"],
                case["reference_current_limit_a"],
                resistance,
            )
            ts, bw, delay = (
                case["sample_period_s"],
                case["controller_bandwidth_rad_s"],
                case["duty_delay_samples"],
            )
            lead = (delay + 0.5) * ts + 1 / bw
            angle += math.degrees(omega * lead)
            last_q = reference[i - 1] if i else 0.0
            sensed_q = control["iq_start_a"][i]
            anchor = float(
                np.clip(sensed_q + (last_q - sensed_q) * (-math.expm1(-bw * delay * ts)), -1, 1)
            )
            predicted = [current_static["applied_nm"], angle, lead, anchor]
            if not np.allclose(
                predicted,
                [float(row[k]) for k in ("present_nm", "preview_deg", "horizon_s", "anchor_q_a")],
                atol=1e-10,
                rtol=0,
            ):
                raise ValueError("preview uses different timing or sampled state")
        val, dv = env.nodes(angle)
        unit = np.asarray(
            inverse_clarke(*inverse_park(0.0, 1.0, env.zero + 4 * math.radians(angle)))
        )
        phases = omega * dv[:, 1:] + resistance * AXIS[:, None] * unit
        if mode == "preview-slew":
            flux = np.array([np.interp(anchor, AXIS, curve) for curve in val[:, 1:].T])
            phases += bw * (val[:, 1:] - flux)
        q = float(row["iq_a"])
        k = 0 if q < 0 else 1
        applied = float(np.interp(q, AXIS, val[:, 0]))
        required = np.ptp(phases[k] + (q - AXIS[k]) * (phases[k + 1] - phases[k]))
        limit = case["reference_current_limit_a"]
        if (
            abs(q) > limit + 1e-11
            or required > case["dc_bus_v"] + 1e-9
            or not np.allclose(
                [applied, required],
                [float(row["applied_nm"]), float(row["required_v"])],
                atol=1e-9,
                rtol=0,
            )
        ):
            raise ValueError("issued current exceeds headroom or predicts a different torque")
        optimal = []
        for k in range(2):
            gradient = phases[k + 1] - phases[k]
            origin = phases[k] - AXIS[k] * gradient
            tc = val[k + 1, 0] - val[k, 0]
            err0 = val[k, 0] - AXIS[k] * tc - target
            matrix = [[gradient[a] - gradient[b], 0.0] for a, b in PHASE_PAIRS] + [
                [tc, -1],
                [-tc, -1],
            ]
            rhs = [case["dc_bus_v"] - origin[a] + origin[b] for a, b in PHASE_PAIRS] + [-err0, err0]
            fit = linprog(
                [0, 1],
                A_ub=matrix,
                b_ub=rhs,
                bounds=[(max(-limit, AXIS[k]), min(limit, AXIS[k + 1])), (0, None)],
                method="highs",
            )
            if fit.success:
                optimal.append(fit.fun)
            elif fit.status != 2:
                raise ValueError(f"independent command optimization failed: {fit.message}")
        if (
            not optimal
            or abs(abs(applied - target) - min(optimal)) > 1e-8
            or row["status"] != ("within" if abs(applied - target) < 1e-10 else "clipped")
        ):
            raise ValueError(f"issued current misses the closest feasible torque at tick {i}")
        reference[i] = q
    return reference

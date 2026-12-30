"""Gao IROS2017 Eq10--12 bidirectional joint-effort identification conditions."""

import argparse
import hashlib
import json
import math
from pathlib import Path

import numpy as np

from benchmarks.classic_paper_components import gao_features, load
from oeal.multiphysics import rk4

SOURCE_SHA = "bd60e493be864429e03e7c77d7dd1b153e536d1012dac8e7b3f0541093ac4313"
RATED_NM, J, KP, KI = 100.0, 0.2, 500.0, 1500.0  # declared synthetic SI scale and PI
DT = 0.001
GRAVITY_PEAK = 450.0  # normalized permille, not actual source geometry


def gravity(q):
    return GRAVITY_PEAK * math.sin(q)


def parts(v, temp):
    speed = abs(math.degrees(v))
    base = 58.47 + (322.6 - 1.374 * temp) * (-math.expm1(-speed / (12.32 + 3.125 * temp)))
    coefficient = 0.114 + 0.02908 * math.exp(-speed / 2.585)
    sign = 1.0 if v > 0 else -1.0 if v < 0 else 0.0
    return base, coefficient, sign


def friction(v, temp, effort):
    base, coefficient, sign = parts(v, temp)
    return sign * (base + coefficient * abs(effort))


def load_from_motor(v, temp, motor, independent=False):
    """Eq16 implicit load includes inertia; contraction reference is independent."""
    if independent:
        effort = motor
        for _ in range(24):
            effort = motor - friction(v, temp, effort)
        return effort
    base, c, sign = parts(v, temp)
    shifted = motor - sign * base
    side = 1.0 if shifted >= 0 else -1.0
    return shifted / (1 + sign * c * side)


def target(t, direction, speed, vary):
    return direction * math.radians(speed + (20 * math.sin(math.tau * t) if vary else 0.0))


def traverse(direction, speed, temp, mode, vary=False):
    """Actual native scalar dynamics; direction ±1, no reversal within traverse."""
    from scipy.integrate import solve_ivp

    q0 = math.radians(-100 * direction)
    v0 = target(0, direction, speed, vary)
    initial = np.array([q0, v0, friction(v0, temp, gravity(q0))])

    # PI integrator state directly in normalized motor torque, not source controller.
    def motor_command(t, s):
        q, v, integral = s
        if mode == "constrained":
            return gravity(q) + friction(v, temp, gravity(q))
        return gravity(q) + KP * (target(t, direction, speed, vary) - v) + integral

    def rhs(t, s, independent=False):
        q, v, _ = s
        motor = motor_command(t, s)
        effort = load_from_motor(v, temp, motor, independent)
        acc = (effort - gravity(q)) * RATED_NM / 1000 / J
        di = 0.0 if mode == "constrained" else KI * (target(t, direction, speed, vary) - v)
        return np.array([v, acc, di])

    grid = [0.0]
    states = [initial]
    for k in range(round(8.0 / DT)):
        t = k * DT
        nxt = rk4(rhs, t, states[-1], DT)
        grid.append((k + 1) * DT)
        states.append(nxt)
        if direction * nxt[0] >= math.radians(100):
            break
    if direction * states[-1][0] < math.radians(100):
        raise ValueError("traverse did not reach endpoint")
    ts = np.asarray(grid)
    native = np.asarray(states)
    oracle = solve_ivp(
        lambda t, s: rhs(t, s, True),
        (0.0, float(ts[-1])),
        initial,
        method="DOP853",
        t_eval=ts,
        rtol=1e-10,
        atol=1e-12,
        max_step=0.005,
    )
    if not oracle.success:
        raise ValueError("independent scalar reference failed")
    err = np.max(np.abs(native - oracle.y.T), axis=0)
    model = load("gao")
    rows = []
    compiled_error = load_error = balance_error = 0.0
    for t, s in zip(ts, native, strict=True):
        q, v, _ = s
        motor = motor_command(float(t), s)
        effort = load_from_motor(v, temp, motor)
        f = friction(v, temp, effort)
        from_comp = model.step(gao_features(math.degrees(v), temp, effort), {})["outputs"][
            "friction_norm"
        ]
        compiled_error = max(compiled_error, abs(f - from_comp))
        load_error = max(load_error, abs(effort - load_from_motor(v, temp, motor, True)))
        balance_error = max(balance_error, abs(motor - effort - f))
        rows.append([math.degrees(q), math.degrees(v), motor, effort, f, gravity(q)])
    data = np.asarray(rows)
    if direction < 0:
        data = data[::-1].copy()
    if np.any(np.diff(data[:, 0]) <= 0):
        raise ValueError("nonmonotonic source-pair position")
    return data, dict(
        direction=direction,
        speed_deg_s=speed,
        temp_c=temp,
        mode=mode,
        vary=vary,
        native_steps=len(ts) - 1,
        actual_integrated_span_deg=float(data[-1, 0] - data[0, 0]),
        max_abs_load_permille=float(np.max(np.abs(data[:, 3]))),
        max_abs_speed_deg_s=float(np.max(np.abs(data[:, 1]))),
        max_reference_state_error=err.tolist(),
        compiled_friction_max_permille=compiled_error,
        independent_load_max_permille=load_error,
        torque_balance_max_permille=balance_error,
    )


def pair(positive, negative, negative_angle_offset=0.0):
    # Common selected central source-range angles. Negative misregistration only
    # affects pairing lookup; it is not an author-recorded encoder offset.
    q = np.linspace(-80.0, 80.0, 161)
    p = np.column_stack([np.interp(q, positive[:, 0], positive[:, k]) for k in range(1, 6)])
    n = np.column_stack(
        [np.interp(q + negative_angle_offset, negative[:, 0], negative[:, k]) for k in range(1, 6)]
    )
    # Fields v,motor,total load,signed friction,gravity. Eq11/12:
    ghat = (p[:, 1] + n[:, 1]) / 2
    fhat = (p[:, 1] - n[:, 1]) / 2
    symmetric_gravity = GRAVITY_PEAK * np.sin(np.radians(q))
    true_nominal = np.array([friction(math.radians(50), 25.0, g) for g in symmetric_gravity])
    # Pair algebra decomposes bias into direction-dependent efforts/friction.
    paired_friction = (p[:, 3] - n[:, 3]) / 2
    differential_load = (p[:, 2] - n[:, 2]) / 2
    paired_load = (p[:, 2] + n[:, 2]) / 2
    friction_asymmetry = (p[:, 3] + n[:, 3]) / 2
    # Independent interpolation identities preserve components at evaluated q.
    return dict(
        points=len(q),
        negative_angle_offset_deg=negative_angle_offset,
        gravity_rms_error_permille=float(np.sqrt(np.mean((ghat - symmetric_gravity) ** 2))),
        gravity_peak_error_permille=float(np.max(np.abs(ghat - symmetric_gravity))),
        friction_rms_error_permille=float(np.sqrt(np.mean((fhat - true_nominal) ** 2))),
        friction_peak_error_permille=float(np.max(np.abs(fhat - true_nominal))),
        direction_speed_mismatch_rms_deg_s=float(np.sqrt(np.mean((p[:, 0] + n[:, 0]) ** 2))),
        pair_identity_max_permille=float(
            max(
                np.max(np.abs(fhat - paired_friction - differential_load)),
                np.max(np.abs(ghat - paired_load - friction_asymmetry)),
            )
        ),
        differential_total_load_rms_permille=float(np.sqrt(np.mean(differential_load**2))),
        friction_asymmetry_rms_permille=float(np.sqrt(np.mean(friction_asymmetry**2))),
        paired_friction_vs_nominal_rms_permille=float(
            np.sqrt(np.mean((paired_friction - true_nominal) ** 2))
        ),
    )


def run(pdf):
    if hashlib.sha256(Path(pdf).read_bytes()).hexdigest() != SOURCE_SHA:
        raise ValueError("wrong source PDF")
    configs = [
        (1, 50.0, 25.0, "constrained", False),
        (-1, 50.0, 25.0, "constrained", False),
        (1, 50.0, 25.0, "pi", False),
        (-1, 50.0, 25.0, "pi", False),
        (-1, 55.0, 25.0, "pi", False),
        (-1, 50.0, 35.0, "pi", False),
        (1, 50.0, 25.0, "pi", True),
    ]
    results = [traverse(*c) for c in configs]
    d = [x[0] for x in results]
    pairs = [
        dict(label="ideal_source_pair", **pair(d[0], d[1])),
        dict(label="native_pi_pair", **pair(d[2], d[3])),
        dict(label="speed_mismatch", **pair(d[2], d[4])),
        dict(label="temperature_mismatch", **pair(d[2], d[5])),
        dict(label="negative_angle_registration_5deg", **pair(d[2], d[3], 5.0)),
        dict(label="changing_speed_and_inertia", **pair(d[6], d[3])),
    ]
    return dict(
        doi="10.1109/IROS.2017.8206141",
        source_sha256=SOURCE_SHA,
        source="Eq10-12, Eq16, Table I/II, p3030-3031",
        source_pair_conditions=dict(
            payload_kg=5.0, position_limits_deg=[-100, 100], temperature_c=25.0
        ),
        assumed_fixture=dict(
            rated_output_nm=RATED_NM,
            inertia_kg_m2=J,
            gravity_peak_permille=GRAVITY_PEAK,
            velocity_kp_permille_per_rad_s=KP,
            velocity_ki_permille_per_rad=KI,
            dt_s=DT,
        ),
        traverses=[x[1] for x in results],
        pairs=pairs,
        original_scientific_acceptance=False,
        hardware_acceptance=False,
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source-pdf", required=True)
    p.add_argument("--out", required=True)
    args = p.parse_args()
    Path(args.out).write_text(json.dumps(run(args.source_pdf), indent=2, sort_keys=True) + "\n")

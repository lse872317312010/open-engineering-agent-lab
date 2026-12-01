"""Test instantaneous shaft-torque feasibility along each prescribed v53 speed trajectory."""

import argparse
import json
import math
from pathlib import Path

import numpy as np
from p7_cycle_plant import CyclePlant
from p9_target_verify import DAMPING, INERTIA, PERIOD, TABLE_SHA, field_reader

CASES = {
    "nominal": (0.0, 0.042, 1),
    "holdout": (2.35, 0.061, 1),
    "mirror": (-2.35, -0.061, -1),
    "blind_positive": (4.65, 0.053, 1),
    "blind_negative": (-4.65, -0.053, -1),
}
DOMAINS = {
    "full_map_rectangle": ((-0.6, 0.0, 0.6), (-1.5, 0.0, 1.5)),
    "guard_enclosing_square": ((-0.54, 0.0, 0.54), (-0.54, 0.0, 0.54)),
}
EPS_NM = 1e-12


def command(initial_deg, load_nm, direction, ticks):
    ticks = np.asarray(ticks)
    if direction not in (-1, 1) or not np.issubdtype(ticks.dtype, np.integer):
        raise ValueError("expected integer control ticks and a signed direction")
    if np.any(ticks < 0) or np.any(ticks >= 600):
        raise ValueError("sample the 600 interval starts from tick 0 through 599")
    t = ticks * PERIOD
    ramp = 0.015
    target = direction * 2
    acceleration = np.where(ticks < 300, target / ramp, 0.0)
    speed = target * np.minimum(t / ramp, 1.0)
    during = np.minimum(t, ramp)
    distance = 0.5 * target / ramp * during**2 + target * np.maximum(t - ramp, 0.0)
    theta = math.radians(initial_deg) + distance
    load = np.where(ticks >= 150, load_nm, 0.0)
    return theta, speed, acceleration, load, INERTIA * acceleration + DAMPING * speed + load


def torque_bounds(evaluate, angles_rad, id_nodes, iq_nodes):
    """Min/max of all subrectangle vertices, including shared internal current-grid lines."""
    angles = np.asarray(angles_rad)
    if angles.ndim != 1 or not np.isfinite(angles).all():
        raise ValueError("angles must be a finite vector")
    d, q = np.meshgrid(id_nodes, iq_nodes, indexing="ij")
    count = d.size
    _, torques = evaluate(
        np.repeat(angles, count), np.tile(d.ravel(), len(angles)), np.tile(q.ravel(), len(angles))
    )
    values = np.asarray(torques).reshape(len(angles), count)
    return values.min(axis=1), values.max(axis=1)


def spot_check(table, zero, evaluate):
    # Independent path: stationary αβ currents are passed to the same native plant that
    # runs the closed loop; it uses power-basis cubic coefficients rather than B-splines.
    native = CyclePlant(table, zero)
    rng = np.random.default_rng(53001)
    theta = rng.uniform(-3 * math.pi, 3 * math.pi, 128)
    theta[:5] = np.deg2rad([0.0, -0.01, 89.99, 90.0, 90.01])
    d = rng.uniform(-0.6, 0.6, len(theta))
    q = rng.uniform(-1.5, 1.5, len(theta))
    native_torque = []
    for x, yd, yq in zip(theta, d, q, strict=True):
        frame = zero + 4 * x
        ab = complex(yd, yq) * np.exp(1j * frame)
        native_torque.append(native.sample(np.array([ab.real, ab.imag]), x).torque_nm)
    native_torque = np.array(native_torque)
    _, other_torque = evaluate(theta, d, q)
    error = float(max(abs(native_torque - other_torque)))
    if error > EPS_NM:
        raise ValueError("independent native field reproduction disagrees")
    lo, hi = torque_bounds(evaluate, theta, *DOMAINS["full_map_rectangle"])
    if np.any((native_torque < lo - EPS_NM) | (native_torque > hi + EPS_NM)):
        raise ValueError("native evaluation outside computed rectangular envelope")
    return {"seed": 53001, "native_plant_points": len(theta), "max_abs_torque_error_nm": error}


def classify(required, low, high, t_ms):
    # Positive signed gap means more torque is needed than the available maximum.
    gap = required - np.clip(required, low, high)
    outside = np.abs(gap) > EPS_NM
    index = int(np.argmax(abs(gap)))
    edges = np.flatnonzero(np.diff(np.r_[0, outside, 0].astype(int))).reshape(-1, 2)
    windows = [
        {
            "first_tick": int(a),
            "last_tick": int(b - 1),
            "first_ms": float(t_ms[a]),
            "last_ms": float(t_ms[b - 1]),
        }
        for a, b in edges
    ]
    return {
        "sampled_outside": int(np.count_nonzero(outside)),
        "below_minimum_samples": int(np.count_nonzero(gap < -EPS_NM)),
        "above_maximum_samples": int(np.count_nonzero(gap > EPS_NM)),
        "start_envelope_nm": [float(low[0]), float(high[0])],
        "start_required_nm": float(required[0]),
        "worst_gap_nm": float(abs(gap[index])),
        "worst_signed_gap_nm": float(gap[index]),
        "worst_t_ms": float(t_ms[index]),
        "outside_sample_windows": windows,
        "lower_nm": low.tolist(),
        "upper_nm": high.tolist(),
    }


def audit(table):
    zero, field = field_reader(table)
    spot = spot_check(table, zero, field)
    ticks = np.arange(600)
    t_ms = ticks * (PERIOD * 1000)
    cases = {}
    for key, (angle_deg, load_nm, direction) in CASES.items():
        theta, w, dw, load, requested = command(angle_deg, load_nm, direction, ticks)
        bounds = {}
        for domain, (d, q) in DOMAINS.items():
            low, high = torque_bounds(field, theta, d, q)
            bounds[domain] = classify(requested, low, high, t_ms)
        _, initial_torques = field(theta[:1], np.zeros(1), np.zeros(1))
        cases[key] = {
            "initial_mechanical_deg": angle_deg,
            "initial_zero_current_torque_nm": float(initial_torques[0]),
            "load_step_nm": load_nm,
            "direction": direction,
            "speed_ref_rad_s": w.tolist(),
            "reference_theta_mech_deg": np.degrees(theta).tolist(),
            "acceleration_rad_s2": dw.tolist(),
            "signed_load_nm": load.tolist(),
            "required_nm": requested.tolist(),
            **bounds,
        }
    return {
        "schema": "oeal.p9.startup-authority.v1",
        "cycle_table_sha256": TABLE_SHA,
        "model": "SPMSM_001",
        "pole_pairs": 4,
        "electrical_zero_rad": zero,
        "field_angle_period_mech_deg": 90,
        "inertia_kg_m2": INERTIA,
        "damping_nm_s_rad": DAMPING,
        "integration": "analytic integral of signed speed reference",
        "sample_convention": "600 start points in [0,30) ms, using right limits for load and slope",
        "sample_ms": t_ms.tolist(),
        "ramp_end_ms": 15,
        "load_step_ms": 7.5,
        "feasibility_tolerance_nm": EPS_NM,
        "direct_native_check": spot,
        "torque_range_method": "bilinear in rotor dq at fixed periodic-cubic mechanical angle; "
        "evaluate all nine vertices of four intersected current cells",
        "current_nodes_a": {key: {"id": d, "iq": q} for key, (d, q) in DOMAINS.items()},
        "interpretation": "Instantaneous FE torque condition on exact reference motion. "
        "Voltage, slew, three-phase protection and zero initial current further "
        "restrict accessible torque. The guard square encloses the 0.54 A disk; "
        "the predictor does not strictly bound physical current to that disk.",
        "cases": cases,
    }


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--table", required=True, type=Path)
    cli.add_argument("--output", required=True, type=Path)
    args = cli.parse_args()
    args.output.write_text(
        json.dumps(audit(args.table), separators=(",", ":"), allow_nan=False) + "\n"
    )

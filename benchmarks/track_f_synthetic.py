"""Synthetic Track F operator/closed-loop witnesses, not recovered paper checkpoints."""

import argparse
import csv
import itertools
import json
import math
from dataclasses import dataclass
from functools import cache
from pathlib import Path

import numpy as np

from oeal.models.pmsm import (
    MotorParameters,
    PMSMInput,
    PMSMState,
    electromagnetic_torque,
    state_derivative,
)
from oeal.multiphysics import JointParameters, joint_rhs, joint_terms, rk4
from oeal.refined_thermal import CAPACITIES, LINKS, ThermalNetwork


def thermal_euler(t, boundary, conductance, inverse_capacity, loss, dt):
    """Sheng Eq. (4) with external learned functions supplied; SI or consistent units."""
    x, b, g, k, p = map(np.asarray, (t, boundary, conductance, inverse_capacity, loss))
    if (
        x.shape != (4,)
        or b.shape != (2,)
        or g.shape != (4, 6)
        or k.shape != (4,)
        or p.shape != (4,)
        or not all(np.isfinite(a).all() for a in (x, b, g, k, p))
        or not math.isfinite(dt)
        or dt <= 0
        or np.any(k <= 0)
        or np.any(g < 0)
        or np.any(p < 0)
        or np.diag(g).any()
    ):
        raise ValueError("invalid thermal ports")
    return x + dt * k * (p + (g * (np.r_[x, b] - x[:, None])).sum(axis=1))


def tnn_euler(x, b, gamma, theta, pi):
    """Kirchgaessner Eqs. (8,9), 0.5 s normalized recurrence. No author weights."""
    gamma = np.asarray(gamma)
    if gamma.shape != (15,):
        raise ValueError("invalid TNN conductances")
    g = np.zeros((6, 6))
    pairs = np.triu_indices(6, 1)
    g[pairs] = gamma
    g[pairs[::-1]] = gamma
    return thermal_euler(x, b, g[:4], 10.0**np.asarray(theta), pi, 0.5)


def thermal_probe():
    internal = [0, 1, 3, 4]
    boundary = [2, 5]
    order = internal + boundary
    g = np.zeros((6, 6))
    for i, j, r in LINKS:
        g[i, j] = g[j, i] = 1 / r
    g = g[np.ix_(order, order)]
    k = 1 / CAPACITIES[internal]
    native = ThermalNetwork(0.5)
    native.temperatures = np.array([35.0, 30.0, 28.0, 38.0, 32.0, 26.0])
    a = native.temperatures[internal].copy()
    b = a.copy()
    c = a.copy()
    detuning = np.array([3.0, -1.0, 5.0, 2.0])
    d = a + detuning
    phi = np.eye(4) + 0.5 * k[:, None] * (g[:4, :4] - np.diag(g[:4].sum(axis=1)))
    gaps = np.zeros(4)
    for n in range(300):
        p = np.array([
            8 + 3 * np.sin(n / 15), 4 + 2 * np.cos(n / 7), 1.0,
            4 + 2 * np.sin(n / 5), 2.0, 0.5,
        ])
        z = native.temperatures[boundary]
        an = 100 * tnn_euler(
            a / 100, z / 100, g[np.triu_indices(6, 1)], np.log10(k), p[internal] / 100,
        )
        bn = thermal_euler(b, z, g[:4], k, p[internal], 0.5)
        dn = thermal_euler(d, z, g[:4], k, p[internal], 0.5)
        cn = np.array([
            c[i] + 0.5 * k[i] * (
                p[internal[i]] + sum(g[i, j] * (np.r_[c, z][j] - c[i]) for j in range(6))
            )
            for i in range(4)
        ])
        hybrid = native.temperatures.copy()
        hybrid[internal] = a
        rate = np.max(abs((an - a) / 0.5 - native.rates(hybrid, p)[internal]))
        native.advance(p)
        gaps = np.maximum(
            gaps,
            [
                max(np.max(abs(an - bn)), np.max(abs(an - cn))),
                rate,
                np.max(abs(dn - bn - np.linalg.matrix_power(phi, n + 1) @ detuning)),
                np.max(abs(bn - native.temperatures[internal])),
            ],
        )
        a, b, c, d = an, bn, cn, dn
    if max(gaps[:3]) > 1e-9 or gaps[3] < 0.01:
        raise AssertionError(gaps)
    return dict(
        steps=300, operator_degC=gaps[0], native_rate_K_s=gaps[1], detuning_K=gaps[2],
        euler_zoh_gap_K=gaps[3], weights="none", data="synthetic",
    )


@dataclass(frozen=True)
class Rotor:
    inertia_kg_m2: float = 0.25
    viscous_friction_nms: float = 0.0


H = 0.005
T1, T2, TC = 0.25, 0.3, 0.01
A = np.array([
    [0, 0, -1 / T1, 0],
    [0, 0, 1 / T2, -1 / T2],
    [1 / TC, -1 / TC, 0, 0],
    [0, 0, 0, 0],
])
B = np.array([1 / T1, 0, 0, 0])
PLANT = JointParameters(
    ratio=1, load_inertia_kg_m2=T2, stiffness_nm_per_rad=1 / TC,
    damping_nms=0, motor_coulomb_nm=0, load_coulomb_nm=0,
    load_viscous_nms=0, transmission_error_rad=0,
)
MOVES = (-1.0, -0.5, 0.0, 0.5, 1.0)


@cache
def transition():
    # SciPy is optional for the rest of OEAL.
    from scipy.linalg import expm

    z = expm(np.block([[A, B[:, None]], [np.zeros((1, 5))]]) * H)
    return z[:4, :4], z[:4, 4]


def as_native(x):
    return np.array([x[2] * TC, x[0], 0.0, x[1]])


def from_native(x, load):
    return np.array([x[1], x[3], joint_terms(x, PLANT)[3], load])


def native_advance(x, u, load):
    return rk4(lambda _, s: joint_rhs(s, Rotor(), PLANT, u, load), 0, x, H)


def predict(x, moves):
    phi, bd = transition()
    out = []
    for u in moves:
        x = phi @ x + bd * u
        out.append(x)
    return np.array(out)


def select_move(x, target, limit=0.6):
    """Synthetic exhaustive finite-alphabet MPC, N=3/Nc=2. No inferred paper Q/R."""
    candidates = []
    for u, v in itertools.product(MOVES, repeat=2):
        y = predict(x, (u, v, v))
        if np.max(abs(y[:, :2])) > 0.8 or np.max(abs(y[:, 2])) > limit:
            continue
        cost = float(
            np.sum(3 * (y[:, 0] - target)**2 + 6 * (y[:, 1] - target)**2 + 0.5 * y[:, 2]**2)
            + 0.03 * (u * u + 2 * v * v)
        )
        candidates.append((cost, u, v))
    return min(candidates) if candidates else None


def observation_gain(a=0.8, p=35.0):
    q1 = 4 * a * p * T1
    q2 = T1 / T2 + 1 - T1 * TC * (4 * a * a + 2) * p * p
    q3 = 4 * a * p * T1 * (TC * T2 * p * p - 1)
    q4 = -T1 * T2 * TC * p**4
    return np.array([q1 / T1, q3 / T2, q2 / TC, q4])


def mechanical_probe():
    gain = observation_gain()
    phi, bd = transition()
    # Three banks and positive synthetic innovation smoothing.
    banks = np.array([[0, 0, -0.3, -0.3], [0, 0, 0, 0], [0, 0, 0.3, 0.3]])
    costs = np.ones(3) * 0.01
    banks_stale = banks.copy()
    actual = as_native(np.zeros(4))
    previous = 0.0
    errs, stale, zoh, rows = [], [], [], []
    infeasible = 0
    for n in range(250):
        load = 0.0 if n < 80 else 0.2
        target = 0.2 if n >= 10 else 0.0
        y = from_native(actual, load)
        alpha = 1 / costs
        alpha /= sum(alpha)
        x = alpha @ banks
        chosen = select_move(x, target)
        if chosen is None:
            infeasible += 1
            raise AssertionError("synthetic MPC fixture unexpectedly infeasible")
        _, u, _ = chosen
        innov = y[0] - banks[:, 0]
        costs = 0.97 * costs + 0.03 * np.abs(innov) + 1e-9
        banks += H * (banks @ A.T + u * B + innov[:, None] * gain)
        # Failure witness: observer integrates prior actuator command, same measured w1.
        staleinnov = y[0] - banks_stale[:, 0]
        banks_stale += H * (banks_stale @ A.T + previous * B + staleinnov[:, None] * gain)
        yn = phi @ y + bd * u
        actual = native_advance(actual, u, load)
        full = from_native(actual, load)
        zoh.append(np.max(abs(full - yn)))
        errs.append(abs(banks[1, 3] - load))
        stale.append(abs(banks_stale[1, 3] - load))
        rows.append([
            n * H, y[0], y[1], y[2], load, u, x[3], float(alpha[1]), target, chosen[0],
        ])
        previous = u
    return dict(
        steps=len(rows), forecast_native_rk4_max_error=max(zoh),
        load_mae_same_epoch=float(np.mean(errs)), load_mae_stale_epoch=float(np.mean(stale)),
        stale_changes_estimated_load=bool(np.max(abs(np.array(errs) - stale)) > 1e-6),
        predicted_infeasible_steps=infeasible,
        impossible_case_rejected=select_move(np.array([2.0, 2.0, 2.0, 0.0]), 0.2) is None,
        max_actual_shaft_pu=float(max(abs(r[3]) for r in rows)),
        speed_mae=float(np.mean([abs(r[2] - r[8]) for r in rows])),
    ), rows


def magnetic_params(q):
    """Synthetic saturation fit, no paper motor calibration."""
    return MotorParameters(
        0.15, 0.0008, 0.0025 - 0.000035 * q - 0.0000005 * q * q,
        0.034 - 0.00025 * q, 5, 0.001,
    )


def torque(x, q):
    return electromagnetic_torque(PMSMState(x, q), magnetic_params(q))


def mtpa(radius):
    from scipy.optimize import brentq

    if not 0 < radius <= 20:
        raise ValueError("outside synthetic fit domain")

    # q depends on angle. Include derivative of both identified fits.
    def derivative(a):
        x = -radius * math.sin(a)
        q = radius * math.cos(a)
        p = magnetic_params(q)
        f = p.q_inductance_h
        m = p.flux_linkage_wb
        dq = -radius * math.sin(a)
        dx = -radius * math.cos(a)
        return (
            dq * (m + (p.d_inductance_h - f) * x)
            + q * ((-0.00025 - (-0.000035 - 0.000001 * q) * x) * dq
                   + (p.d_inductance_h - f) * dx)
        )

    a = brentq(derivative, 0, math.pi / 2)
    return -radius * math.sin(a), radius * math.cos(a)


def required_voltage(x, q, omega):
    p = magnetic_params(q)
    w = omega * p.pole_pairs
    return (
        p.stator_resistance_ohm * x - w * p.q_inductance_h * q,
        p.stator_resistance_ohm * q + w * (p.d_inductance_h * x + p.flux_linkage_wb),
    )


def magnetic_probe():
    gap = error = 0.0
    rows = []
    for r in range(1, 21):
        x, q = mtpa(r)
        best = max(
            torque(-r * math.sin(a), r * math.cos(a)) for a in np.linspace(0, math.pi / 2, 4097)
        )
        gap = max(gap, abs(best - torque(x, q)))
        for omega in (50.0, 300.0, 900.0):
            vd, vq = required_voltage(x, q, omega)
            state = PMSMState(x, q, omega)
            dx = state_derivative(state, PMSMInput(vd, vq, torque(x, q)), magnetic_params(q))
            error = max(error, abs(dx.id_a), abs(dx.iq_a))
            rows.append([
                r, omega, x, q, torque(x, q), math.hypot(vd, vq),
                int(math.hypot(vd, vq) <= 48 / math.sqrt(3)), math.hypot(x, q),
            ])
    return dict(
        points=len(rows), grid_gap_Nm=gap, native_steady_current_rate_A_s=error,
        statically_infeasible_points=sum(not r[6] for r in rows), voltage_limit_V=48 / math.sqrt(3),
        condition=(
            "frozen static map at each operating point; no dynamic differential inductance inferred"
        ),
    ), rows


def run(out):
    out.mkdir(parents=True, exist_ok=False)
    m, mech = mechanical_probe()
    v, mag = magnetic_probe()
    result = dict(
        scope="synthetic-only",
        scientific_acceptance="not_evaluated",
        closed_loop_admission="blocked",
        TNN_and_OLTEM=thermal_probe(), Wrobel=m, Yan=v,
    )
    (out / "summary.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    tables = (
        (
            "mechanical.csv",
            "time_s,w1_pu,w2_pu,shaft_pu,load_pu,applied_pu,"
            "load_est_pu,classic_weight,target_pu,cost",
            mech,
        ),
        (
            "magnetic.csv",
            "radius_a,omega_rad_s,id_a,iq_a,torque_nm,voltage_v,feasible,radius_actual_a",
            mag,
        ),
    )
    for name, header, rows in tables:
        with (out / name).open("w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(header.split(","))
            w.writerows(rows)
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    print(json.dumps(run(parser.parse_args().output), indent=2))

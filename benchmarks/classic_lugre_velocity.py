"""LuGre Eq.15 velocity observer, continuous SPR and held sampled-clock bounds."""

import argparse
import hashlib
import json
import math
from pathlib import Path

import numpy as np

from benchmarks.classic_paper_components import load, lugre_features
from oeal.multiphysics import rk4

SOURCE_SHA = "f9916aa030348ae2eb2a42b29b05b179f9a89a8eda47881f7ef26136fe5cfc7a"
S0, S1, S2, FC, FS, VS = 1e5, math.sqrt(1e5), 0.4, 1.0, 1.5, 0.001
M, H, K, Z = 1.0, 100.0, 0.5, FS / S0
DT, DURATION = 0.0001, 3.0
INITIAL = np.array([0.0, 0.0, 5e-6, 0.0])  # x,v,z,zhat; source z initial unknown


def reference(t):
    if t >= 2.0:
        return 0.0, 0.0
    a = math.pi * t / 2
    b = math.tau * t
    return (
        0.003 * math.sin(a) ** 2 * math.sin(b),
        0.003
        * (
            math.pi * math.sin(a) * math.cos(a) * math.sin(b)
            + math.tau * math.sin(a) ** 2 * math.cos(b)
        ),
    )


def rate(v, scale=1.0):
    return abs(v) * S0 / (scale * (FC + (FS - FC) * math.exp(-((v / VS) ** 2))))


def friction(v, z, scale=1.0):
    dz = v - rate(v, scale) * z
    return dz, S0 * z + S1 * dz + S2 * v


def continuous_rhs(t, state, bias=0.0, scale=1.0, compensate=True):
    _, v, z, zh = state
    vr, ar = reference(t)
    dz, force = friction(v, z, scale)
    vm = v + bias
    dz_h = vm - rate(vm) * zh - K * (vm - vr)
    est = S0 * zh + S1 * dz_h + S2 * vm
    u = -H * (vm - vr) + M * ar + (est if compensate else 0.0)
    return np.array([v, (u - force) / M, dz, dz_h])


def transformed_rhs(t, y):
    # Nominal continuous theorem, independent realizable error coordinates.
    r, delta, pos, z = y
    vr, _ = reference(t)
    e = r - S1 / M * delta
    v = vr + e
    return np.array(
        [
            -H / M * r - (S0 / M - H * S1 / M**2) * delta,
            -rate(v) * delta + K * e,
            v,
            v - rate(v) * z,
        ]
    )


def energy(t, state):
    _, v, z, zh = state
    e = v - reference(t)[0]
    delta = z - zh
    w = e + S1 / M * delta
    b = S0 / M - H * S1 / M**2
    p = 1 / b
    value = p * w * w + delta * delta / K
    derivative = -2 * p * H / M * w * w - 2 * (rate(v) / K + S1 / M) * delta * delta
    rhs = continuous_rhs(t, state)
    ddelta = rhs[2] - rhs[3]
    dw = rhs[1] - reference(t)[1] + S1 / M * ddelta
    actual = 2 * p * w * dw + 2 * delta * ddelta / K
    return value, derivative, actual


def metrics(times, states, forces, bias, scale):
    refs = np.array([reference(t)[0] for t in times])
    errors = states[:, 1] - refs
    mask = times >= 2.5
    return dict(
        tracking_rms_m_s=float(np.sqrt(np.mean(errors**2))),
        terminal_true_velocity_rms_m_s=float(np.sqrt(np.mean(errors[mask] ** 2))),
        terminal_measured_velocity_rms_m_s=float(np.sqrt(np.mean((errors[mask] + bias) ** 2))),
        terminal_position_drift_m=float(states[-1, 0] - states[np.flatnonzero(mask)[0], 0]),
        peak_true_error_m_s=float(np.max(np.abs(errors))),
        final_force_estimation_error_n=float(forces[-1, 0] - forces[-1, 1]),
        final_z_error_m=float(states[-1, 2] - states[-1, 3]),
        bias_m_s=bias,
        plant_fc_fs_scale=scale,
    )


def force_pair(t, state, bias, scale):
    _, v, z, zh = state
    _, f = friction(v, z, scale)
    vm = v + bias
    dz = vm - rate(vm) * zh - K * (vm - reference(t)[0])
    return f, S0 * zh + S1 * dz + S2 * vm


def continuous_case(bias=0.0, scale=1.0, compensate=True):
    from scipy.integrate import solve_ivp

    grid = np.linspace(0.0, DURATION, round(DURATION / DT) + 1)

    def rhs(t, x):
        return continuous_rhs(t, x, bias, scale, compensate)

    states = [INITIAL.copy()]
    for t in grid[:-1]:
        states.append(rk4(rhs, float(t), states[-1], DT))
    states = np.array(states)
    # Independently transformed system for valid theorem assumptions. For negative
    # cases use independent adaptive integration of the unchanged physical equations.
    nominal = bias == 0.0 and scale == 1 and compensate
    if nominal:
        delta = INITIAL[2] - INITIAL[3]
        transformed_initial = [INITIAL[1] + S1 / M * delta, delta, INITIAL[0], INITIAL[2]]
        oracle = solve_ivp(
            transformed_rhs,
            (0, DURATION),
            transformed_initial,
            method="DOP853",
            rtol=1e-11,
            atol=1e-14,
            max_step=0.001,
            t_eval=grid,
        )
        if not oracle.success:
            raise RuntimeError(oracle.message)
        r, d, pos, z = oracle.y
        expected = np.column_stack(
            [pos, r - S1 / M * d + np.array([reference(t)[0] for t in grid]), z, z - d]
        )
        checks = np.array([energy(t, s) for t, s in zip(grid, states, strict=True)])
        extra = dict(
            energy_identity_max=float(np.max(np.abs(checks[:, 1] - checks[:, 2]))),
            max_positive_energy_step=float(max(0, np.max(np.diff(checks[:, 0])))),
            initial_storage=float(checks[0, 0]),
            final_storage=float(checks[-1, 0]),
        )
    else:
        oracle = solve_ivp(
            rhs,
            (0, DURATION),
            INITIAL,
            method="DOP853",
            rtol=1e-11,
            atol=1e-14,
            max_step=0.001,
            t_eval=grid,
        )
        if not oracle.success:
            raise RuntimeError(oracle.message)
        expected = oracle.y.T
        extra = {}
    result = metrics(
        grid,
        states,
        np.array([force_pair(t, s, bias, scale) for t, s in zip(grid, states, strict=True)]),
        bias,
        scale,
    )
    return dict(
        kind="continuous",
        compensate=compensate,
        native_steps=len(grid) - 1,
        max_oracle_by_state=np.max(np.abs(states - expected), axis=0).tolist(),
        **extra,
        **result,
    )


def sampled_case(period, bias=0.0, plant_dt=DT):
    # Plant continuous over held actuator, observer updated from sampled velocity.
    # Source does not prescribe a discrete clock. At 100us existing compiled
    # friction model advances base zhat, exact held correction superimposed.
    model = load("lugre")
    substeps = round(period / plant_dt)
    observer_substeps = round(period / DT)
    state = INITIAL.copy()
    clock_count = round(DURATION / period)
    ts, states, pairs = [0.0], [state.copy()], [force_pair(0.0, state, bias, 1.0)]
    max_force_error = max_observer_error = 0.0
    executed = 0
    terminated = False
    for j in range(clock_count):
        t = j * period
        _, v, z, zh = state
        vm = v + bias
        if abs(vm) > 0.5:
            terminated = True
            break
        vr, ar = reference(t)
        e = vm - vr
        feature = lugre_features(vm)
        compiled = model.step(feature, {"zn": float(zh / Z)})
        raw = FS * compiled["outputs"]["force_norm"] - S1 * K * e
        exact_dz = vm - rate(vm) * zh - K * e
        max_force_error = max(max_force_error, abs(raw - (S0 * zh + S1 * exact_dz + S2 * vm)))
        a = rate(vm)

        def phi(h, a=a):
            return -math.expm1(-a * h) / a if a else h

        exact_next = zh + phi(period) * exact_dz
        next_zh = compiled["state"]["zn"] * Z - K * e * phi(DT)
        for _ in range(observer_substeps - 1):
            step = model.step(feature, {"zn": float(next_zh / Z)})
            next_zh = step["state"]["zn"] * Z - K * e * phi(DT)
        max_observer_error = max(max_observer_error, abs(next_zh - exact_next))
        u = -H * e + M * ar + raw

        def plant(_, x, u=u):
            dz, f = friction(x[1], x[2])
            return np.array([x[1], (u - f) / M, dz, 0.0])

        for k in range(substeps):
            state = rk4(plant, t + k * plant_dt, state, plant_dt)
            executed += 1
        state[3] = next_zh
        ts.append((j + 1) * period)
        states.append(state.copy())
        pairs.append((friction(state[1], state[2])[1], raw))
    if terminated:
        return dict(
            kind="sampled",
            period_s=period,
            plant_step_s=plant_dt,
            bias_m_s=bias,
            native_steps=executed,
            terminated_scope_exceeded=True,
            peak_abs_velocity_m_s=float(np.max(np.abs(np.array(states)[:, 1]))),
        )
    result = metrics(np.array(ts), np.array(states), np.array(pairs), bias, 1.0)
    return dict(
        kind="sampled",
        period_s=period,
        plant_step_s=plant_dt,
        native_steps=executed,
        terminated_scope_exceeded=False,
        compiled_force_max_n=max_force_error,
        held_observer_state_max_m=max_observer_error,
        **result,
    )


def run(source_pdf):
    if hashlib.sha256(Path(source_pdf).read_bytes()).hexdigest() != SOURCE_SHA:
        raise ValueError("wrong source PDF")
    cases = [
        continuous_case(),
        continuous_case(bias=0.0002),
        continuous_case(scale=1.2),
        continuous_case(compensate=False),
    ]
    cases += [sampled_case(t) for t in (0.0001, 0.001, 0.005, 0.01)]
    cases += [sampled_case(0.001, 0.0002), sampled_case(0.001, plant_dt=DT / 2)]
    return dict(
        doi="10.1109/9.376053",
        source_sha256=SOURCE_SHA,
        source="Table I, Eq15, Theorem2 p424",
        source_parameters=dict(sigma0=S0, sigma1=S1, sigma2=S2, Fc=FC, Fs=FS, vs=VS, m=M),
        assumed_controller=dict(H=H, k=K),
        cases=cases,
        original_scientific_acceptance=False,
        hardware_acceptance=False,
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-pdf", required=True)
    parser.add_argument("--out", required=True)
    args = parser.parse_args()
    Path(args.out).write_text(json.dumps(run(args.source_pdf), indent=2, sort_keys=True) + "\n")

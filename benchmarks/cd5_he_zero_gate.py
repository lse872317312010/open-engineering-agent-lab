"""He 2026 Eq. 12–13: conditional dual-sample zero-crossing and FFRLS witness.

Native PMSM trajectories and exact ZOH are compared. Inputs are prescribed
synthetic average voltages, not the original DSP/PWM or measurement data.
"""

import argparse
import csv
import itertools
import json
import math
from pathlib import Path

import numpy as np

from oeal.models.pmsm import MotorParameters, PMSMInput, PMSMState, state_derivative

P = MotorParameters(0.64, 0.0055, 0.0055, 0.142, 4, 0.001)
X = np.array([-0.64 / 0.0055, 1 / 0.0055, 0.142 / 0.0055])
S = np.array([100.0, 200.0, 25.0])
T = 250e-6
Q = 4 / (1.5 * P.pole_pairs * P.flux_linkage_wb)
N = 1200
PHASE = np.exp(-1j * np.array([0.0, 2 * math.pi / 3, -2 * math.pi / 3]))
theta0 = 0.0


def integ(z, h):
    return np.expm1(z * h) / z if z else h


def coeff(h, w, x):
    s, b, c = x
    z = np.exp(-1j * w * h)
    return z, np.exp(s * h) * z, b * integ(s, h) * z, c * integ(s - 1j * w, h) * 1j * w


def exact(i, u, h, w, x=X):
    z, g, m, f = coeff(h, w, x)
    return g * i + m * u - f


def rhs(i, t, u, w):
    v = np.exp(-1j * w * t) * u
    d = state_derivative(
        PMSMState(i.real, i.imag, w / P.pole_pairs, 0.0), PMSMInput(v.real, v.imag, 0.0), P
    )
    return complex(d.id_a, d.iq_a)


def native_step(i, u, h, w):
    dt = h / 8
    for k in range(8):
        t = k * dt
        a = rhs(i, t, u, w)
        b = rhs(i + dt * a / 2, t + dt / 2, u, w)
        c = rhs(i + dt * b / 2, t + dt / 2, u, w)
        d = rhs(i + dt * c, t + dt, u, w)
        i += dt * (a + 2 * b + 2 * c + d) / 6
    return i


def abc(i, theta):
    return np.real(i * np.exp(1j * theta) * PHASE)


def zero_crossing(i, u, h, w, theta):
    vs = np.array([abc(exact(i, u, t, w), theta + w * t) for t in np.linspace(0, h, 33)])
    # A zero at either end is an ambiguity, not sign-known. Dense physical oracle
    # detects reversals at 33 points; not proof for arbitrary waveforms.
    return bool(np.any((vs.min(axis=0) <= 1e-10) & (vs.max(axis=0) >= -1e-10)))


def reg(i, j, u, h, w, x):
    z, g, m, f = coeff(h, w, x)
    a = np.array([h * z * i, h * u, -1j * h * w])
    delta = (g - (1 + h * x[0]) * z) * i + (m - h * x[1]) * u - f + 1j * h * w * x[2]
    y = j - z * i - delta
    return np.vstack([a.real, a.imag]), np.array([y.real, y.imag])


def fixture(rpm, inj, frequency):
    w = rpm * math.tau / 60 * P.pole_pairs
    i = complex(0, Q)
    z, g, m, f = coeff(T, w, X)
    groups = []
    mx = 0.0
    maxv = 0.0
    for k in range(N):
        theta = theta0 + w * k * T
        target = complex(inj * np.sin(math.tau * frequency * (k + 1) * T), Q)
        u = (target - g * i + f) / m
        mid = native_step(i, u, T / 2, w)
        u2 = np.exp(-1j * w * T / 2) * u
        end = native_step(mid, u2, T / 2, w)
        mx = max(mx, abs(end - target), abs(mid - exact(i, u, T / 2, w)))
        maxv = max(maxv, abs(u))
        cross1 = zero_crossing(i, u, T / 2, w, theta)
        cross2 = zero_crossing(mid, u2, T / 2, w, theta + w * T / 2)
        groups.append((i, mid, end, u, u2, theta, cross1, cross2))
        i = end
    return groups, mx, maxv


def gate(i, theta, w, Ts, absolute=True, strict=False):
    delta = (abs(w) if absolute else w) * Ts
    limit = abs(i) * math.sin(delta)
    m = min(abs(abc(i, theta)))
    return bool(m > limit if strict else m >= limit)


def use_policy(policy, g0, g1):
    if policy == "none":
        return [True, True]
    if policy == "start":
        return [g0, g0]
    if policy == "both":
        return [g0 and g1] * 2
    if policy == "row":
        return [g0, g1]
    raise ValueError(policy)


def plant_measured(group, noise):
    i, mid, end, u, u2, theta, c1, c2 = group
    return i + noise[0], mid + noise[1], end + noise[2], u, u2, theta, c1, c2


def estimate(groups, w, policy, Ts, abs_speed, forget_time, noise, strict=False):
    p = np.eye(3) * 100
    x = np.array([-100.0, 160.0, 22.0]) / S
    traces = []
    reg_rows = []
    rejected = 0
    accepted = 0
    cross_accepted = 0
    cross_total = 0
    periods = 0
    for k, g in enumerate(groups):
        i, mid, end, u, u2, theta, c1, c2 = plant_measured(g, noise[k])
        g0 = gate(i, theta, w, Ts, abs_speed, strict)
        g1 = gate(mid, theta + w * T / 2, w, Ts, abs_speed, strict)
        selected = use_policy(policy, g0, g1)
        outcomes = [c1, c2]
        cross_total += sum(outcomes)
        cross_accepted += sum(c and s for c, s in zip(outcomes, selected, strict=True))
        accepted += sum(selected)
        rejected += 2 - sum(selected)
        periods += bool(any(selected))
        if forget_time or any(selected):
            p = p / 0.999
        xx = x * S
        for sample, yes in zip([(i, mid, u, T / 2), (mid, end, u2, T / 2)], selected, strict=True):
            if not yes:
                continue
            aa, yy = reg(*sample, w, xx)
            A = aa * S
            # Frozen true-coefficient regression for rank, independent of recursive state.
            at, _ = reg(*sample, w, X)
            reg_rows.extend(at * S)
            for ai, yi in zip(A, yy, strict=True):
                gain = p @ ai / (1 + ai @ p @ ai)
                x = x + gain * (yi - ai @ x)
                p = p - np.outer(gain, ai) @ p
        vals = x * S
        pars = [-vals[0] / vals[1], 1 / vals[1], vals[2] / vals[1]] if vals[1] != 0 else [None] * 3
        traces.append(
            [
                k,
                int(g0),
                int(g1),
                int(c1),
                int(c2),
                *map(int, selected),
                *pars,
                *np.linalg.eigvalsh(p),
            ]
        )
        if not np.all(np.isfinite(x)) or max(abs(x)) > 1000:
            break
    sv = np.linalg.svd(np.asarray(reg_rows), compute_uv=False) if reg_rows else np.zeros(3)
    # Use strict 1e-8 relative, not condition proof. No accepted data: rank zero.
    return dict(
        accepted_half_rows=accepted,
        rejected_half_rows=rejected,
        accepted_periods=periods,
        total_periods=len(traces),
        crossing_half_rows=cross_total,
        crossing_admitted=cross_accepted,
        terminal=traces[-1][7:10],
        singular_values=sv.tolist(),
        rank=int(sum(sv > max(sv) * 1e-8)),
        status="complete" if len(traces) == len(groups) else "stopped",
    ), traces


# Geometry: exact uniform phase acceptance formula and 120,000-angle independent scan.
def geometry(rpm, Ts):
    w = rpm * math.tau / 60 * P.pole_pairs
    delta = abs(w) * Ts
    cell = math.pi / 3
    shift = (abs(w) * T / 2) % cell
    if delta > math.pi / 2:
        return None
    amax = max(0.0, 1 - 2 * delta / cell)
    both = (max(0.0, shift - 2 * delta) + max(0.0, cell - shift - 2 * delta)) / cell
    phase = np.linspace(0, math.tau, 120000, endpoint=False) + 0.000001

    def gate(angle):
        return np.min(
            np.abs(np.cos(angle[:, None] - np.array([0.0, 2 * math.pi / 3, -2 * math.pi / 3]))),
            axis=1,
        ) >= math.sin(delta)

    g0 = gate(phase)
    g1 = gate(phase + w * T / 2)
    a = float(np.mean(g0))
    b = float(np.mean(g0 & g1))
    assert abs(amax - a) < 1e-4 and abs(both - b) < 1e-4
    return dict(
        rpm=rpm,
        Ts=Ts,
        delta_rad=delta,
        mid_phase_rad=shift,
        single_exact=amax,
        both_exact=both,
        single_dense=a,
        both_dense=b,
    )


# Source-operating simulations use 0.5 A, 10 Hz. Other geometries are diagnostic.
CASES = [
    ("source500", 500, 0.5, 10),
    ("source2000", 2000, 0.5, 10),
    ("rated3000", 3000, 0.5, 10),
    ("reverse2000", -2000, 0.5, 10),
    ("standstill_dynamic", 0, 0.5, 10),
    ("500_no_injection", 500, 0.0, 10),
    ("2000_no_injection", 2000, 0.0, 10),
    ("500_fast_injection", 500, 0.5, 200),
]
POLICIES = [
    ("none", T, True, False, False),
    ("start_T", T, True, False, False),
    ("both_T", T, True, False, False),
    ("both_halfT", T / 2, True, False, False),
    ("both_halfT_time", T / 2, True, True, False),
    ("row_halfT", T / 2, True, False, False),
    ("literal_signed_both_halfT", T / 2, False, False, False),
    ("strict_both_halfT", T / 2, True, False, True),
]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="new evidence directory")
    args = parser.parse_args()
    if not __debug__:
        raise RuntimeError("Run with assertions enabled")
    output = args.output
    output.mkdir(parents=True, exist_ok=False)
    results = []
    trace = []
    fixtures = []
    for name, rpm, inj, freq in CASES:
        groups, mx, maxv = fixture(rpm, inj, freq)
        w = rpm * math.tau / 60 * P.pole_pairs
        rng = np.random.default_rng(1072)
        n = (rng.normal(size=(N + 1, 2)) + 1j * rng.normal(size=(N + 1, 2))) * 0.02
        # continuity of ADC: end sample of one period is same noise instance as next start.
        noise = np.column_stack([n[:-1, 0], n[:-1, 1], n[1:, 0]])
        for k, g in enumerate(groups):
            i, j, h, u, v, theta, a, b = g
            q = noise[k]
            fixtures.append(
                [
                    name,
                    k,
                    *[part for x in [i, j, h, u, v] for part in [x.real, x.imag]],
                    theta,
                    int(a),
                    int(b),
                    *[part for x in q for part in [x.real, x.imag]],
                ]
            )
        for label, Ts, abs_speed, forget, strict in POLICIES:
            policy = (
                "none"
                if label == "none"
                else "start"
                if label.startswith("start")
                else "row"
                if label.startswith("row")
                else "both"
            )
            for amp, nz in [(0.0, np.zeros((N, 3), complex)), (0.02, noise)]:
                r, rows = estimate(groups, w, policy, Ts, abs_speed, forget, nz, strict)
                results.append(
                    dict(
                        case=name,
                        rpm=rpm,
                        injection_amp_a=inj,
                        injection_hz=freq,
                        profile=label,
                        adc_noise_sigma_a=amp,
                        Ts=Ts,
                        abs_speed=abs_speed,
                        physical_time_forgetting=forget,
                        strict=strict,
                        native_exact_max_a=mx,
                        fixture_max_voltage_v=maxv,
                        **r,
                    )
                )
                trace.extend([[name, label, amp, *t] for t in rows])
            print(
                name,
                label,
                r["accepted_half_rows"],
                r["crossing_admitted"],
                r["rank"],
                r["terminal"],
                flush=True,
            )
    geom = [
        geometry(rpm, Ts) for rpm in [0, 500, 2000, 3000, 4000, 5000, -2000] for Ts in [T, T / 2]
    ]
    p = output
    (p / "results.json").write_text(
        json.dumps(dict(results=results, geometry=geom), indent=2, allow_nan=False)
    )
    with (p / "trace.csv").open("w") as f:
        wr = csv.writer(f)
        wr.writerow(
            [
                "case",
                "policy",
                "adc_sigma_a",
                "period",
                "g0",
                "g1",
                "true_cross0",
                "true_cross1",
                "accepted0",
                "accepted1",
                "R_ohm",
                "L_H",
                "psi_Wb",
                "cov_eig1",
                "cov_eig2",
                "cov_eig3",
            ]
        )
        wr.writerows(trace)

    with (p / "fixture.csv").open("w") as f:
        w = csv.writer(f)
        w.writerow(
            [
                "case",
                "period",
                "i0_d",
                "i0_q",
                "i1_d",
                "i1_q",
                "i2_d",
                "i2_q",
                "u0_d",
                "u0_q",
                "u1_d",
                "u1_q",
                "theta0",
                "cross0",
                "cross1",
                "n0_d",
                "n0_q",
                "n1_d",
                "n1_q",
                "n2_d",
                "n2_q",
            ]
        )
        w.writerows(fixtures)
    # Eq12 analytic neutral cancellation across midpoint for fixed sign pattern.
    # Timing and bus are deliberately synthetic, not author parameter values.
    rows = []
    td, ton, toff, Vdc, Vce, Vd, pwm_period = 2e-6, 0.2e-6, 0.4e-6, 380.0, 1.5, 1.0, 250e-6
    a = td + ton
    b = toff
    for s in itertools.product([-1, 1], repeat=3):
        if abs(sum(s)) == 3:
            continue
        s = np.array(s)
        gl = np.where(s > 0, -a, -b)
        gr = np.where(s > 0, b, a)

        def calc(g, s=s):
            return Vdc / pwm_period * (g - g.mean()) - (Vce + Vd) / 2 * (s - s.mean())

        E1, E2 = calc(gl), calc(gr)
        collapsed = (Vdc / pwm_period * (b - a) / 2 - (Vce + Vd) / 2) * (s - s.mean())
        assert np.max(abs(E1 - E2)) < 1e-12 and np.max(abs(E1 - collapsed)) < 1e-12
        rows.append(
            dict(
                sign=s.tolist(),
                left_v=E1.tolist(),
                right_v=E2.tolist(),
                collapsed_v=collapsed.tolist(),
            )
        )
    (p / "eq12.json").write_text(
        json.dumps(
            dict(
                synthetic_params=dict(
                    td=td, ton=ton, toff=toff, Vdc=Vdc, Vce=Vce, Vd=Vd, T=pwm_period
                ),
                rows=rows,
            ),
            indent=2,
        )
    )
    print("Eq12 neutral cancellation verified in all six balanced sign combinations.")


if __name__ == "__main__":
    main()

"""Xiang conditional voltage identifiability and independent DFT/ZOH witness.

Known nonlinear labeling cannot resolve a linear inverter voltage residual
that is indistinguishable from winding resistance. Synthetic tests only.
"""

import argparse
import csv
import json
import math
from dataclasses import replace
from pathlib import Path

import numpy as np
from scipy.integrate import solve_ivp

from oeal.models.pmsm import MotorParameters, PMSMInput, PMSMState, state_derivative
from oeal.multiphysics import rk4


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="new evidence directory")
    args = parser.parse_args()
    if not __debug__:
        raise RuntimeError("Run with assertions enabled")
    output = args.output
    output.mkdir(parents=True, exist_ok=False)
    T = 1e-4
    FS = 10000.0
    L0 = 0.0012
    R0 = 2.0
    AMPL = 5.0
    PHASE = 0.31
    BASE = MotorParameters(R0, L0, L0, 1.2, 4, 2.8e-6)
    FREQS = (100.0, 200.0, 400.0, 800.0)

    def phase_shape(i):
        return 0.25 * np.tanh(i / 0.2)

    def shape(i):
        return (2 / 3) * (phase_shape(i) + phase_shape(0.5 * i))

    def net_residual(i, r):
        return r * i + shape(i)

    def dc_curve(i, r, ron):
        return r * i + net_residual(i, ron)

    curr = np.geomspace(0.02, 5.0, 20)
    cal = []
    for name, R, ron in [("A", 2.0, 0.2), ("B", 2.2, 0.0)]:
        u = dc_curve(curr, R, ron)
        slopes = np.diff(u[-6:]) / np.diff(curr[-6:])
        Rbar = float(np.mean(slopes))
        Udead = float(np.mean(u[-6:] - Rbar * curr[-6:]))
        mot = replace(BASE, stator_resistance_ohm=R)
        derivative_error = []
        for i, v in zip(curr, u, strict=True):
            va = v - net_residual(i, ron)
            d = state_derivative(
                PMSMState(float(i), 0.0, 0.0, 0.0), PMSMInput(float(va), 0.0, 0.0), mot
            )
            derivative_error.append(abs(d.id_a))
        cal.append(
            dict(
                case=name,
                true_R=R,
                ron=ron,
                measured_pr_ref_v=u.tolist(),
                currents_a=curr.tolist(),
                Rbar=Rbar,
                Udead=Udead,
                labels_v=(u - Rbar * curr).tolist(),
                native_equilibrium_max_slope_a_per_s=max(derivative_error),
            )
        )
    RBAR = cal[0]["Rbar"]
    assert abs(RBAR - cal[1]["Rbar"]) < 1e-12

    def req(t, f):
        return AMPL * math.cos(math.tau * f * t + PHASE)

    def force(t, i, f, R, ron, mode):
        r = req(t, f)
        if mode == "shape_comp":
            # Perfect analytic label mapping from the stated DC calibration under known fixture,
            # not trained weights or an approximation to author FFNN.
            comp = dc_curve(i, R, ron) - RBAR * i
        else:
            comp = 0.0
        return r + comp - net_residual(i, ron)

    def native_continuous(f, R, ron, mode):
        mot = replace(BASE, stator_resistance_ohm=R)
        N = 1000 if f == 200 else round(10 * FS / f)
        warm = round(0.1 * FS)
        ts = np.arange(warm + N) * T

        def exact_rhs(t, x):
            return [(force(t, x[0], f, R, ron, mode) - R * x[0]) / L0]

        # Independent scalar DOP853 with tightened tolerances, continuous input as source Eq7.
        sol = solve_ivp(
            exact_rhs,
            [0, ts[-1]],
            [0.0],
            t_eval=ts,
            method="DOP853",
            rtol=2e-11,
            atol=2e-12,
            max_step=T / 4,
        )
        assert sol.success
        i = np.array([0.0])
        vals = [0.0]

        def rhs(t, x):
            ud = force(t, float(x[0]), f, R, ron, mode)
            d = state_derivative(
                PMSMState(float(x[0]), 0.0, 0.0, 0.0), PMSMInput(float(ud), 0.0, 0.0), mot
            )
            return np.array([d.id_a])

        for k in range(len(ts) - 1):
            for j in range(8):
                i = rk4(rhs, ts[k] + j * T / 8, i, T / 8)
            vals.append(float(i[0]))
        vals = np.asarray(vals)
        exact = sol.y[0]
        t = ts[warm:]
        vals0 = vals[warm:]
        exact0 = exact[warm:]
        u = np.array([req(tk, f) for tk in t])
        actual = np.array([force(tk, ik, f, R, ron, mode) for tk, ik in zip(t, vals0, strict=True)])
        return t, u, actual, vals0, exact0, float(np.max(abs(vals - exact)))

    def dft(t, x, f):
        return (2 / len(t)) * np.dot(x, np.exp(-1j * math.tau * f * t))

    def estimate(t, u, i, f):
        U, current_phasor = dft(t, u, f), dft(t, i, f)
        z = U / current_phasor
        return [float(z.real), float(z.imag / (math.tau * f))], U, current_phasor

    def motor_gain_case(f, R, L, g):
        mot = replace(BASE, stator_resistance_ohm=R, d_inductance_h=L, q_inductance_h=L)
        N = 1000 if f == 200 else round(10 * FS / f)
        phi = math.tau * f * T
        a = math.exp(-R * T / L)
        b = -math.expm1(-R * T / L) / R
        Z = (np.exp(1j * phi) - a) / b
        Iphasor = g * AMPL * np.exp(1j * PHASE) / Z
        i = np.array([Iphasor.real])
        e = i.copy()
        rows = []
        mx = 0.0
        for k in range(N):
            t = k * T
            u = req(t, f)
            act = g * u
            rows.append([t, u, act, float(i[0]), float(e[0])])

            def rhs(time, x, act=act):
                d = state_derivative(
                    PMSMState(float(x[0]), 0.0, 0.0, 0.0), PMSMInput(act, 0.0, 0.0), mot
                )
                return np.array([d.id_a])

            for j in range(8):
                i = rk4(rhs, t + j * T / 8, i, T / 8)
            e = a * e + b * act
            mx = max(mx, float(abs(i[0] - e[0])))
        arr = np.array(rows)

        def inverse(u, cur):
            U, current_phasor = dft(arr[:, 0], u, f), dft(arr[:, 0], cur, f)
            Z = U / current_phasor
            bd = math.sin(phi) / Z.imag
            ad = math.cos(phi) - bd * Z.real
            R = (1 - ad) / bd
            L = -R * T / math.log(ad)
            return [float(R), float(L)]

        return arr, mx, inverse(arr[:, 1], arr[:, 3]), inverse(arr[:, 2], arr[:, 3])

    raw = []
    results = []
    ambiguities = []
    held_rows = []
    held = []
    for f in FREQS:
        for mode in ["uncompensated", "shape_comp"]:
            traces = []
            for name, R, ron in [("A", 2.0, 0.2), ("B", 2.2, 0.0)]:
                t, u, actual, i, exact, mx = native_continuous(f, R, ron, mode)
                est, U, current_phasor = estimate(t, u, i, f)
                actual_est, Ua, _ = estimate(t, actual, i, f)
                err = U - Ua
                results.append(
                    dict(
                        case=name,
                        frequency_hz=f,
                        mode=mode,
                        samples=len(t),
                        native_independent_max_a=mx,
                        R_true=R,
                        L_true=L0,
                        r_on=ron,
                        Rbar=RBAR,
                        reference_estimate=est,
                        actual_terminal_estimate=actual_est,
                        voltage_residue_phasor_v=[float(err.real), float(err.imag)],
                        current_phasor_mag_a=abs(current_phasor),
                    )
                )
                traces.append(i)
                raw.extend(
                    [
                        [name, mode, f, k, *r]
                        for k, r in enumerate(zip(t, u, actual, i, exact, strict=True))
                    ]
                )
            delta = max(abs(traces[0] - traces[1]))
            assert delta < 1e-8
            ambiguities.append(
                dict(frequency_hz=f, mode=mode, max_A_B_same_reference_current_gap_a=float(delta))
            )
        pair = []
        for name, R, L, g in [("gainA", 2.0, 0.0012, 0.90), ("gainB", 2.2, 0.00132, 0.99)]:
            a, mx, est, act = motor_gain_case(f, R, L, g)
            pair.append(a[:, 3])
            held.append(
                dict(
                    case=name,
                    frequency_hz=f,
                    true_R=R,
                    true_L=L,
                    gain=g,
                    native_exact_max_a=mx,
                    reference_exact_ZOH_RL=est,
                    actual_terminal_exact_ZOH_RL=act,
                    samples=len(a),
                )
            )
            held_rows.extend([[name, f, k, *v] for k, v in enumerate(a)])
        delta = float(max(abs(pair[0] - pair[1])))
        assert delta < 1e-8
        ambiguities.append(
            dict(frequency_hz=f, mode="held_gain_scale", max_A_B_same_reference_current_gap_a=delta)
        )
    # Multi-frequency parameter information with unknown linear inverter drop r and voltage gain g.
    # model current from commanded voltage phasor. All quantities normalized before SVD.
    scale = np.array([2.0, 0.0012, 0.2, 0.9])

    def multi(z, known_gain=False, known_ron=False):
        x = z * scale
        R, L, r, g = x
        a = g * AMPL / (R + r + 1j * math.tau * np.array(FREQS) * L)
        return np.r_[a.real, a.imag]

    J = np.column_stack(
        [(multi(np.ones(4) + 1e-5 * d) - multi(np.ones(4) - 1e-5 * d)) / (2e-5) for d in np.eye(4)]
    )
    rank = []
    for tag, columns in [
        ("unknown_R_L_ron_gain", [0, 1, 2, 3]),
        ("known_gain", [0, 1, 2]),
        ("known_gain_ron", [0, 1]),
    ]:
        sv = np.linalg.svd(J[:, columns], compute_uv=False)
        rank.append(dict(case=tag, singular_values=sv.tolist(), rank=int(sum(sv > sv[0] * 1e-8))))
    # Geometry of uncertainty at known aligned current phasor: δZ=E/current_phasor, an exact disk.
    # For amplitude error epsilon, use the source reference and analytic current magnitude.
    bounds = []
    for f in FREQS:
        w = math.tau * f
        Z = complex(R0, w * L0)
        current_phasor = AMPL / abs(Z)
        maxeps = min(0.0405 * R0, 0.0391 * w * L0) * current_phasor
        for eps in [0.05, 0.1, 0.25, 0.5]:
            bounds.append(
                dict(
                    frequency_hz=f,
                    current_amp_a=current_phasor,
                    epsilon_v=eps,
                    R_worst_ohm=eps / current_phasor,
                    L_worst_h=eps / (w * current_phasor),
                    R_worst_percent=100 * eps / current_phasor / R0,
                    L_worst_percent=100 * eps / (w * current_phasor * L0),
                    epsilon_to_guarantee_sourceerror_targets_v=maxeps,
                )
            )
    p = output
    (p / "results.json").write_text(
        json.dumps(
            dict(
                dc_calibration=cal,
                continuous=results,
                held_gain=held,
                indistinguishability=ambiguities,
                multi_frequency_rank=rank,
                uncertainty=bounds,
            ),
            indent=2,
        )
    )
    for name, rows, header in [
        (
            "continuous.csv",
            raw,
            [
                "case",
                "mode",
                "frequency_hz",
                "sample",
                "t_s",
                "ref_v",
                "actual_v",
                "native_i_a",
                "independent_i_a",
            ],
        ),
        (
            "held.csv",
            held_rows,
            [
                "case",
                "frequency_hz",
                "sample",
                "t_s",
                "ref_v",
                "actual_v",
                "native_i_a",
                "independent_i_a",
            ],
        ),
    ]:
        with (p / name).open("w") as f:
            wr = csv.writer(f)
            wr.writerow(header)
            wr.writerows(rows)
    print("DC Rbar", RBAR, "Udead", cal[0]["Udead"], "rank", rank)
    for r in results:
        if r["frequency_hz"] == 200:
            print("200Hz", r)
    for r in held:
        if r["frequency_hz"] == 200:
            print("held200Hz", r)
    print(
        "data rows",
        len(raw),
        len(held_rows),
        "max gap",
        max(x["max_A_B_same_reference_current_gap_a"] for x in ambiguities),
    )

    # For any balanced phase current, linear residual contributes zero common-mode voltage.
    zc = []
    for theta in np.arange(6) * math.pi / 3:
        for i in curr:
            phase_i = i * np.cos(theta - np.array([0.0, 2 * math.pi / 3, -2 * math.pi / 3]))
            residualA = 0.2 * phase_i + phase_shape(phase_i)
            residualB = phase_shape(phase_i)
            dd = (2 / 3) * np.cos(theta - np.array([0.0, 2 * math.pi / 3, -2 * math.pi / 3]))
            da = float(dd @ (2.0 * phase_i + residualA))
            db = float(dd @ (2.2 * phase_i + residualB))
            zc.append(
                dict(
                    theta=theta,
                    amplitude_a=float(i),
                    common_difference_v=float(np.mean(residualA) - np.mean(residualB)),
                    d_axis_reference_difference_v=da - db,
                )
            )
    assert max(abs(x["common_difference_v"]) for x in zc) < 1e-12
    assert max(abs(x["d_axis_reference_difference_v"]) for x in zc) < 1e-12

    # Small residual with saturated S-shape dominant even at 5 A:
    # D(tanh plateau)=.5V per phase -> d-axis plateau 2/3V; 0.1Ω*5A=0.5V.
    def phase_shape(i):
        return 0.5 * np.tanh(i / 0.2)

    u = dc_curve(curr, 2.0, 0.10)
    rb = float(np.mean(np.diff(u[-6:]) / np.diff(curr[-6:])))
    RBAR = rb
    data = []
    trace = []
    for mode in ["uncompensated", "shape_comp"]:
        pair = []
        for name, R, r in [("A", 2.0, 0.1), ("B", 2.1, 0.0)]:
            t, u, actual, i, exact, mx = native_continuous(200.0, R, r, mode)
            er, U, current_phasor = estimate(t, u, i, 200.0)
            ea, Ua, _ = estimate(t, actual, i, 200.0)
            pair.append(i)
            data.append(
                dict(
                    case=name,
                    R=R,
                    r_on=r,
                    Rbar=rb,
                    mode=mode,
                    reference_estimate=er,
                    actual_terminal_estimate=ea,
                    native_independent_max_a=mx,
                )
            )
            trace.extend(
                [
                    [name, mode, k, *r]
                    for k, r in enumerate(zip(t, u, actual, i, exact, strict=True))
                ]
            )
        assert max(abs(pair[0] - pair[1])) < 1e-8
    (p / "supplement.json").write_text(
        json.dumps(
            dict(
                zero_sequence=zc,
                dominant_plateau=data,
                plateau_d_axis_v=2 / 3,
                linear_drop_at5A=0.5,
            ),
            indent=2,
        )
    )
    with (p / "supplement.csv").open("w") as f:
        w = csv.writer(f)
        w.writerow(
            ["case", "mode", "sample", "t_s", "ref_v", "actual_v", "native_i_a", "independent_i_a"]
        )
        w.writerows(trace)
    print(
        "120 angle calibration comparisons: linear zero-sequence cancels. Smaller residual Rbar",
        rb,
    )
    print(data)


if __name__ == "__main__":
    main()

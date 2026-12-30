"""Zhao observer-voltage input diagnostic: synthetic fast/slow scoped evidence.

No actual ASMO/PLL, author waveforms, source PDF binary, switching reproduction,
or independent hardware assessment. Native current loop uses exact angle.
"""

import argparse
import cmath
import csv
import hashlib
import io
import json
import math
import tempfile
from pathlib import Path
from types import SimpleNamespace

import numpy as np

from benchmarks import reproduce_hu_fscd
from benchmarks.reproduce_hu_fscd import advance_electrical
from oeal import algorithm_model, current_control, foc, paper_source, transforms
from oeal.current_control import CurrentPIParameters, CurrentPIState, current_control_step
from oeal.foc import average_svpwm, decoupling_voltage
from oeal.models import pmsm
from oeal.models.pmsm import MotorParameters, PMSMInput, PMSMState, state_derivative
from oeal.transforms import clarke, inverse_clarke, inverse_park, park

BASE = "16ee3aed32eced3660cf187d3bc334fd26417e4d"
ARCHIVE_BASE = "0d39f657a69a3bf1e8d756443e76484cdebed855"
PINS = {
    "src/oeal/models/pmsm.py": (
        pmsm,
        "494ca5dd0bfeb062340ed3f2d67f814ad6afdd3f65e3fa44fcf35eb05e0e404f",
    ),
    "src/oeal/current_control.py": (
        current_control,
        "a8c89170cd9243892352890c0420cf34aaf6b621a5280b63f0079293ccbc9ff2",
    ),
    "src/oeal/foc.py": (foc, "5f826e246a32898c933fd27ec14594d5f71fbd71b721461c0626a5b35494837c"),
    "src/oeal/transforms.py": (
        transforms,
        "2200ae16d249f61928be4ab471d24d10a01e60d900bc72f2744061f5164e47b0",
    ),
    "src/oeal/algorithm_model.py": (
        algorithm_model,
        "4b626f9d96cc4f3763f6da2e11defc82e1c9fd8143d8a8885c1410b8c85d5984",
    ),
    "src/oeal/paper_source.py": (
        paper_source,
        "811d0f1593726687daa9f559574795ba95f64f44ab8a6fd6c6318df3b4c4b078",
    ),
    "benchmarks/reproduce_hu_fscd.py": (
        reproduce_hu_fscd,
        "92d883adc68f6a95b42f2d6163d2b899f574b616df1c7a27f431df3e50542093",
    ),
}

R = 0.128
L = 0.000153
psi = 0.0166
p = 5
Vdc = 24.0
Ts = 1e-4
H = Ts / 2
amp = 0.60
Ith = 0.2
N = 360
M = MotorParameters(R, L, L, psi, p, 0.001)
pi = CurrentPIParameters(L * 2000, R * 2000, L * 2000, R * 2000, Vdc / math.sqrt(3), 8, 2000)


def C(x):
    return np.array(clarke(*x)[:2])


def Creference(x):
    return np.array([(2 * x[0] - x[1] - x[2]) / 3, (x[1] - x[2]) / math.sqrt(3)])


def abc(i, w, t):
    return np.array(inverse_clarke(*inverse_park(*i, w * t)))


def exact(x, w, t, actual):
    a = complex(-R / L, -w)
    g = cmath.exp(a * H)
    return (
        g * complex(*x)
        + complex(*actual) * cmath.exp(-1j * w * (t + H)) * (-math.expm1(-R / L * H)) / R
        + (-1j * w * psi / L) * (g - 1) / a
    )


def actuation_index(k, ratio):
    if type(k) is not int or k < 1 or ratio not in (0.5, 1.0, 1.5):
        raise ValueError("Unsupported synthetic delay epoch")
    return 2 * k + int(2 * ratio)


def pred(now, prior, ratio):
    return np.clip(now + np.clip(ratio * (now - prior), -1.0, 1.0), -8.0, 8.0)


def linear(x):
    return np.clip(x / Ith, -1, 1)


def cubic(x):
    z = np.clip(x / Ith, -1, 1)
    return z * (3 - z * z) / 2


def path(rpm, direction, noise):
    w = 2 * math.pi * rpm * p / 60
    st = np.array([0.0, 2.5 * direction])
    state = CurrentPIState()
    ref = np.zeros(2)
    truth = []
    refs = []
    actuals = []
    distortions = []
    sat = 0
    error = 0.0
    peak = 0.0
    refpeak = 0.0
    for j in range(2 * (N + 3)):
        t = j * H
        cur = abc(st, w, t)
        if j % 2 == 0:
            k = j // 2
            q = direction * (2.5 if k < 120 else -2.5 if k < 240 else 3.5)
            obs = np.array(
                [st[0], st[1]]
            )  # PI uses exact rotor angle/current; observer compensation not fed back
            ff = decoupling_voltage(M, PMSMState(*obs, w / p, w * t / p))
            out = current_control_step(
                pi,
                state,
                reference_d_a=0.0,
                reference_q_a=q,
                measured_d_a=obs[0],
                measured_q_a=obs[1],
                period_s=Ts,
                feedforward_d_v=ff[0],
                feedforward_q_v=ff[1],
            )
            state = out.next_state
            sat += int(out.voltage_limited)
            a, b, duties = average_svpwm(*inverse_park(out.vd_v, out.vq_v, w * (t + Ts / 2)), Vdc)
            assert min(duties) >= -1e-12 and max(duties) <= 1 + 1e-12
            ref = np.array([a, b])
            refpeak = max(refpeak, np.linalg.norm(ref))
        dv = amp * C(np.sign(cur))
        actual = ref - dv
        peak = max(peak, float(np.max(np.abs(cur))))
        assert np.max(np.abs(cur)) < 8, ("guard", rpm, direction, j, cur)
        truth.append((st.copy(), cur.copy()))
        refs.append(ref.copy())
        actuals.append(actual.copy())
        distortions.append(dv)
        # Half-period held disturbance; actual voltage independent of observer corrections.
        z = advance_electrical(SimpleNamespace(w=w, h=H), M, st, t, *actual, 8)
        ex = exact(st, w, t, actual)
        error = max(error, abs(complex(*z) - ex))
        st = z
    meas = []
    for k in range(N + 3):
        t = k * Ts
        c = truth[2 * k][1].copy()
        if noise:
            # deterministic balanced current-sampling error injection, not author ADC noise
            e = 0.03 * np.array(
                [
                    math.sin(2 * math.pi * 1831 * t + 0.2),
                    math.sin(2 * math.pi * 1831 * t + 0.2 - 2 * math.pi / 3),
                    math.sin(2 * math.pi * 1831 * t + 0.2 + 2 * math.pi / 3),
                ]
            )
            c += e
        meas.append(c)
    return (
        w,
        truth,
        refs,
        actuals,
        distortions,
        meas,
        dict(sat=sat, peak=peak, refpeak=refpeak, max_exact=error),
    )


def replay_fast():
    fields = [
        "rpm",
        "q_direction",
        "noise_fixture",
        "ratio_true",
        "k",
        "actuation_half_index",
        "a_now",
        "b_now",
        "c_now",
        "a_prior",
        "b_prior",
        "c_prior",
        "a_act",
        "b_act",
        "c_act",
        "alpha_ref",
        "beta_ref",
        "alpha_actual",
        "beta_actual",
        "B_alpha",
        "B_beta",
        "C_alpha",
        "C_beta",
        "D_alpha",
        "D_beta",
        "wrong_alpha",
        "wrong_beta",
        "oracle_cubic_alpha",
        "oracle_cubic_beta",
        "pred_a",
        "pred_b",
        "pred_c",
        "d_true",
        "q_true",
    ]
    buf = io.StringIO()
    cw = csv.writer(buf, lineterminator="\n")
    cw.writerow(fields)
    rows = []
    paths = []
    maxclarke = 0.0
    maxrhs = 0.0
    maxbound_violation = -1.0
    maxstep_bound = 0.0
    maxpred_bound = 0.0
    total = 0
    # Reuse one native drive trajectory for all algorithms and all observer timing offsets.
    for rpm in [600, 1000, 1500]:
        for direction in [-1, 1]:
            w, truth, refs, actuals, distortions, meas0, pmeta = path(rpm, direction, False)
            paths.append(dict(rpm=rpm, q_direction=direction, **pmeta))
            for noise in [0, 1]:
                meas = (
                    meas0
                    if not noise
                    else [
                        m
                        + 0.03
                        * np.array(
                            [
                                math.sin(2 * math.pi * 1831 * k * Ts + 0.2 + ph)
                                for ph in [0, -2 * math.pi / 3, 2 * math.pi / 3]
                            ]
                        )
                        for k, m in enumerate(meas0)
                    ]
                )
                for ratio in [0.5, 1.0, 1.5]:
                    st = {
                        key: dict(mis=0, count=0, ss=0.0, peak=0.0)
                        for key in [
                            "A_none",
                            "B_sample_linear",
                            "C_predict_linear",
                            "D_predict_cubic",
                            "wrong_ratio_zero",
                            "oracle_cubic",
                            "oracle_sign",
                        ]
                    }
                    clipped = 0
                    count = 0
                    pe2 = 0.0
                    zero = 0
                    for k in range(2, N):
                        j = actuation_index(k, ratio)
                        at = j * H
                        x, cur = truth[j]
                        now, prior = meas[k], meas[k - 1]
                        raw = ratio * (now - prior)
                        pr = pred(now, prior, ratio)
                        clipped += int(np.any(np.abs(raw) > 1 + 1e-12))
                        count += 1
                        maxpred_bound = max(maxpred_bound, float(np.max(np.abs(pr))))
                        maxstep_bound = max(
                            maxstep_bound, float(np.max(np.abs(np.clip(raw, -1, 1))))
                        )
                        pe2 += float(np.sum((pr - cur) ** 2))
                        zero += int(np.count_nonzero(np.abs(cur) < Ith))
                        wrong = pred(now, prior, 0)
                        alg = {
                            "A_none": np.zeros(3),
                            "B_sample_linear": linear(now),
                            "C_predict_linear": linear(pr),
                            "D_predict_cubic": cubic(pr),
                            "wrong_ratio_zero": cubic(wrong),
                            "oracle_cubic": cubic(cur),
                            "oracle_sign": np.sign(cur),
                        }
                        dirs = {
                            "A_none": np.zeros(3),
                            "B_sample_linear": np.sign(now),
                            "C_predict_linear": np.sign(pr),
                            "D_predict_cubic": np.sign(pr),
                            "wrong_ratio_zero": np.sign(wrong),
                            "oracle_cubic": np.sign(cur),
                            "oracle_sign": np.sign(cur),
                        }
                        u0 = refs[j]
                        ua = actuals[j]
                        btt = distortions[j]
                        sign = np.sign(cur)
                        diff = []
                        for key, rho in alg.items():
                            z = amp * C(rho - rho.mean())
                            maxclarke = max(
                                maxclarke, float(np.max(np.abs(z - amp * Creference(rho))))
                            )
                            zhat = u0 - z
                            res = zhat - ua
                            assert np.max(np.abs(res - (btt - z))) < 1e-12
                            err = float(np.linalg.norm(res))
                            d = st[key]
                            d["ss"] += err * err
                            d["peak"] = max(d["peak"], err)
                            d["mis"] += int(np.count_nonzero(dirs[key] != sign))
                            d["count"] += 3
                            diff.append(res)
                        # Eq32 same-state native RHS: observer voltage-port difference only.
                        native0 = state_derivative(
                            PMSMState(*x, w / p, w * at / p), PMSMInput(*park(*ua, w * at)), M
                        )
                        zhat = u0 - amp * C(cubic(pr))
                        native1 = state_derivative(
                            PMSMState(*x, w / p, w * at / p), PMSMInput(*park(*zhat, w * at)), M
                        )
                        dd = np.array([native1.id_a - native0.id_a, native1.iq_a - native0.iq_a])
                        analytical = np.array(park(*(zhat - ua), w * at)) / L
                        maxrhs = max(maxrhs, float(np.max(np.abs(dd - analytical))))
                        # Eq33 bound with r=0, Vmax=3, Vhat=V=amp.
                        residual = np.abs(amp * (sign - cubic(pr)))
                        bound = 3 * np.abs(sign - cubic(cur)) + 3 * 3 / (2 * Ith) * np.abs(pr - cur)
                        maxbound_violation = max(
                            maxbound_violation, float(np.max(residual - bound))
                        )
                        cw.writerow(
                            [
                                rpm,
                                direction,
                                noise,
                                ratio,
                                k,
                                j,
                                *[
                                    format(float(v), ".17g")
                                    for v in [
                                        *now,
                                        *prior,
                                        *cur,
                                        *u0,
                                        *ua,
                                        *diff[1],
                                        *diff[2],
                                        *diff[3],
                                        *diff[4],
                                        *diff[5],
                                        *pr,
                                        *x,
                                    ]
                                ],
                            ]
                        )
                        total += 1
                    stats = {
                        key: dict(
                            mis_rate=v["mis"] / v["count"],
                            rms_v=math.sqrt(v["ss"] / count),
                            peak_v=v["peak"],
                        )
                        for key, v in st.items()
                    }
                    rows.append(
                        dict(
                            rpm=rpm,
                            q_direction=direction,
                            noise=noise,
                            ratio=ratio,
                            samples=count,
                            predictor_increment_clipped_ratio=clipped / count,
                            phase_near_zero_count=zero,
                            pred_current_rms=math.sqrt(pe2 / (3 * count)),
                            metrics=stats,
                        )
                    )
    # Negative controls: active increment/absolute guards and local C1 derivative at threshold.
    assert pred(np.array([7.9, -7.9, 0.0]), np.array([0.0, 0.0, 0.0]), 1.5).tolist() == [
        8.0,
        -8.0,
        0.0,
    ]
    assert (
        maxpred_bound <= 8
        and maxstep_bound <= 1
        and maxrhs < 1e-8
        and maxclarke < 1e-12
        and maxbound_violation < 1e-12
    )
    eps = 1e-6
    slopes = [
        (cubic(np.array([Ith]))[0] - cubic(np.array([Ith - eps]))[0]) / eps,
        (cubic(np.array([-Ith + eps]))[0] - cubic(np.array([-Ith]))[0]) / eps,
    ]
    assert max(abs(x) for x in slopes) < 1e-4
    trace = buf.getvalue()
    summary = dict(
        paths=paths,
        rows=rows,
        native_half_steps=len(paths) * 2 * (N + 3),
        observer_comparisons=total,
        phase_comparisons=3 * total,
        max_native_exact_error=max(x["max_exact"] for x in paths),
        native_eq32_rhs_delta_max=maxrhs,
        native_clarke_resid=maxclarke,
        eq33_bound_max_excess=maxbound_violation,
        threshold_left_right_near_slopes=slopes,
        max_prediction_step=maxstep_bound,
        max_predicted_current=maxpred_bound,
        trace_sha256=hashlib.sha256(trace.encode()).hexdigest(),
        trace_bytes=len(trace.encode()),
        trace_rows=total,
    )
    # Smooth controlled-current port fixture; actual nonlinear VSI is NOT integrated here.
    # Exact terminal hold for constant d/q reference, then native integration.
    # This isolates predictor response to a deliberately smooth signal rather than plant chattering.
    smooth = []
    sbuf = io.StringIO()
    scw = csv.writer(sbuf, lineterminator="\n")
    scw.writerow(
        [
            "rpm",
            "direction",
            "ratio",
            "k",
            "a_now",
            "b_now",
            "c_now",
            "a_act",
            "b_act",
            "c_act",
            "B_res_alpha",
            "B_res_beta",
            "C_res_alpha",
            "C_res_beta",
            "D_res_alpha",
            "D_res_beta",
        ]
    )
    sferr = 0.0
    sf_peak = 0
    for rpm in [600, 1000, 1500]:
        for direction in [-1, 1]:
            w = 2 * math.pi * rpm * p / 60
            x = np.array([0.0, 2.5 * direction])
            target = complex(*x)
            samples = []
            Sn = 240
            for j in range(2 * (Sn + 3)):
                t = j * H
                samples.append(abc(x, w, t))
                a = complex(-R / L, -w)
                g = cmath.exp(a * H)
                b = cmath.exp(-1j * w * (t + H)) * (-math.expm1(-R / L * H)) / R
                ef = (-1j * w * psi / L) * (g - 1) / a
                cmd = (target - g * complex(*x) - ef) / b
                sf_peak = max(sf_peak, abs(cmd))
                assert abs(cmd) <= Vdc / math.sqrt(3)
                x = advance_electrical(SimpleNamespace(w=w, h=H), M, x, t, cmd.real, cmd.imag, 8)
                sferr = max(sferr, abs(complex(*x) - target))
            for ratio in [0.5, 1.0, 1.5]:
                counts = np.zeros(2, dtype=int)
                ss = np.zeros(3)
                pk = np.zeros(3)
                nn = 0
                for k in range(2, Sn):
                    now = samples[2 * k]
                    pr = pred(now, samples[2 * k - 2], ratio)
                    act = samples[actuation_index(k, ratio)]
                    s = np.sign(act)
                    counts += np.array(
                        [np.count_nonzero(np.sign(now) != s), np.count_nonzero(np.sign(pr) != s)]
                    )
                    raw = amp * C(s)
                    v = [raw - amp * C(q) for q in [linear(now), linear(pr), cubic(pr)]]
                    nn += 1
                    ss += np.array([a @ a for a in v])
                    pk = np.maximum(pk, np.array([np.linalg.norm(a) for a in v]))
                    scw.writerow(
                        [
                            rpm,
                            direction,
                            ratio,
                            k,
                            *[format(float(v), ".17g") for v in [*now, *act, *v[0], *v[1], *v[2]]],
                        ]
                    )
                smooth.append(
                    dict(
                        rpm=rpm,
                        direction=direction,
                        ratio=ratio,
                        n=nn,
                        mis_rate_B=float(counts[0] / (3 * nn)),
                        mis_rate_C=float(counts[1] / (3 * nn)),
                        rms_B_C_D=np.sqrt(ss / nn).tolist(),
                        peak_B_C_D=pk.tolist(),
                    )
                )
    smooth_trace = sbuf.getvalue()
    summary.update(
        smooth=smooth,
        smooth_native_half_steps=6 * 2 * (240 + 3),
        smooth_native_max_error=sferr,
        smooth_native_peak_v=sf_peak,
        smooth_trace_rows=sum(s["n"] for s in smooth),
        smooth_trace_sha256=hashlib.sha256(smooth_trace.encode()).hexdigest(),
        smooth_trace_bytes=len(smooth_trace.encode()),
    )
    assert sferr < 1e-8
    return summary, trace, smooth_trace


def replay_slow():
    P, PSI, TS, _SLOW, N, IQ = 5, 0.0166, 1e-4, 0.01, 200, 4.0
    V_TRUE, LAM, GAIN, EPS, DB, QMIN = 0.6, 0.0609, 0.125, 0.005, 0.02, 0.05

    def RHO(i):
        return (
            max(-1.0, min(1.0, i / 0.2)) if abs(i) >= 0.2 else (i / 0.2) * (3 - (i / 0.2) ** 2) / 2
        )

    def phi(theta, est):
        abc = inverse_clarke(*inverse_park(0, IQ, theta))
        x = [RHO(i) for i in abc]
        return park(*clarke(*x)[:2], est)[0]

    def reference(theta, est):
        a = [-IQ * math.sin(theta - d) for d in (0, 2 * math.pi / 3, -2 * math.pi / 3)]
        x = [
            math.copysign(1, z) if abs(z) >= 0.2 else 0.5 * (z / 0.2) * (3 - (z / 0.2) ** 2)
            for z in a
        ]
        return (2 * x[0] - x[1] - x[2]) / 3 * math.cos(est) + (x[1] - x[2]) / math.sqrt(
            3
        ) * math.sin(est)

    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(
        [
            "rpm",
            "phase_deg",
            "epoch",
            "mode",
            "slow_k",
            "q_inst",
            "qbar",
            "gbar",
            "amplitude_old",
            "amplitude_next",
            "track",
        ]
    )
    results = []
    referr = 0.0
    for rpm in (600, 601, 1000, 1001, 1500):
        om = P * rpm * math.pi / 30
        for deg in (0, 5, 15, 30):
            t0 = math.radians(deg)
            for epoch in ("aligned", "stale_1tick"):
                delay = 0 if epoch == "aligned" else om * TS
                grid = []
                for k in range(N * 100):
                    t = t0 + om * k * TS
                    f = phi(t, t - delay)
                    referr = max(referr, abs(f - reference(t, t - delay)))
                    grid.append(f * f)
                for mode in ("source_point", "block_mean_comparator"):
                    qbar = gbar = 0.0
                    v = 0.3
                    track_count = 0
                    qhist = []
                    vh = []
                    frozen_errors = 0
                    for k in range(N):
                        qk = (
                            grid[k * 100]
                            if mode == "source_point"
                            else sum(grid[k * 100 : k * 100 + 100]) / 100
                        )
                        # Local linearization ed=(Vtrue-Vhat)*phi; current/reference positive,
                        # valid PLL/ADC assumed. Initial HOLD 10 updates and q gate evaluated.
                        old = v
                        qbar = (1 - LAM) * qbar + LAM * qk
                        gbar = (1 - LAM) * gbar + LAM * (V_TRUE - v) * qk
                        track = k >= 10 and qbar > QMIN and om * PSI > 3
                        eps = gbar / (qbar + EPS)
                        d = math.copysign(max(abs(eps) - DB, 0), eps)
                        if track:
                            v = max(0, min(3, v + GAIN * d))
                            track_count += 1
                        elif v != old:
                            frozen_errors += 1
                        w.writerow(
                            [
                                rpm,
                                deg,
                                epoch,
                                mode,
                                k,
                                *[format(x, ".17g") for x in (qk, qbar, gbar, old, v)],
                                int(track),
                            ]
                        )
                        qhist.append(qk)
                        vh.append(v)
                    results.append(
                        dict(
                            rpm=rpm,
                            phase_deg=deg,
                            epoch=epoch,
                            mode=mode,
                            mean_q=sum(qhist) / N,
                            final_qbar=qbar,
                            track_updates=track_count,
                            final_amplitude=v,
                            min_amplitude=min(vh),
                            max_amplitude=max(vh),
                            frozen_register_errors=frozen_errors,
                        )
                    )
    # The local scalar approximation of source Eq34 ignores correlation memory.
    # Exact two-state recurrence with qbar fixed, no deadband/projection and local
    # noiseless equal q. Memory retained, derive 2x2 matrix independently.
    memory = []
    for q in (0.05, 0.11908852996938539, 0.31752212472307645):
        den = q + EPS
        a = 1 - LAM
        mat = np.array([[1 - GAIN * LAM * q / den, -GAIN * a / den], [LAM * q, a]])
        z = np.array([0.3, 0.0])
        e = 0.3
        g = 0.0
        increases = 0
        err = 0
        first_increase = None
        for k in range(100):
            prev = e
            g = a * g + LAM * q * e
            e = e - GAIN * g / den
            z = mat @ z
            err = max(err, np.max(np.abs(z - [e, g])))
            if abs(e) > abs(prev) + 1e-12:
                increases += 1
                if first_increase is None:
                    first_increase = k
        eig = np.linalg.eigvals(mat)
        memory.append(
            dict(
                q=q,
                scalar_multiplier=1 - GAIN * q / den,
                full_matrix_spectral_radius=float(np.max(np.abs(eig))),
                eigenvalues=[[float(x.real), float(x.imag)] for x in eig],
                nonmonotone_abs_error_steps=increases,
                first_increase=first_increase,
                max_matrix_recurrence_difference=float(err),
                final_error_V=e,
            )
        )
    trace = buf.getvalue()
    summary = dict(
        scope=(
            "source Eq23,26–30 local ideal sinusoidal and perfect future current, not full ASMO; "
            "stale angle illustrative; block average comparator is separate not author"
        ),
        referr=referr,
        rows=results,
        linear_memory=memory,
        trace_sha256=hashlib.sha256(trace.encode()).hexdigest(),
        trace_rows=len(results) * N,
    )
    assert referr < 1e-10
    assert all(x["frozen_register_errors"] == 0 for x in results)
    assert all(
        x["track_updates"] == 0
        for x in results
        if x["rpm"] in (600, 1000, 1500)
        and x["phase_deg"] in (0, 30)
        and x["epoch"] == "aligned"
        and x["mode"] == "source_point"
    )
    assert all(x["track_updates"] > 0 for x in results if x["mode"] == "block_mean_comparator")
    return summary, trace


SOURCE_NOTE = (
    "Zhao et al., Machines 14(9)1041; DOI 10.3390/machines14091041. "
    "Derived transcription of official online HTML, not a PDF binary.\n"
    "Eq20 uses two-point current difference times delay-to-period ratio with "
    "inner increment and outer absolute clipping. Eq23 clips normalized phase "
    "current to [-1,1] then evaluates the continuous cubic x*(3-x*x)/2.\n"
    "Correction subtracts reconstructed nonlinear distortion only from the "
    "observer voltage port, not PWM or current controller commands.\n"
)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def verify_native():
    root = Path(__file__).resolve().parents[1]
    for name, (mod, pin) in PINS.items():
        source = root / name
        if Path(mod.__file__).resolve() != source or sha(source.read_bytes()) != pin:
            raise ValueError(f"Native source identity mismatch: {name}")


def compiled_cubic_probe():
    """Piecewise guards stay outside the restricted algebra compiler."""
    digest = sha(SOURCE_NOTE.encode())
    src = paper_source.verify_source(
        {
            "schema": "oeal.paper-source/1",
            "citation": "Zhao et al. 2026 DOI10.3390/machines14091041 Eq20,23; official HTML",
            "source_kind": "transcription",
            "source_sha256": digest,
            "extractor": "utf8",
            "pages": [{"page": 1, "text": SOURCE_NOTE, "sha256": digest}],
        }
    )
    start = SOURCE_NOTE.index("Eq20")
    end = SOURCE_NOTE.index("Correction")
    spec = {
        "schema": "oeal.algorithm-spec/1",
        "id": "zhao-2026-eq23-cubic-interior",
        "source_sha256": digest,
        "period_s": Ts,
        "assumptions": [
            "Host clips phase current divided by 0.2 A to [-1,1] before scalar evaluation.",
            "The algebra compiler cannot implement saturation or actual observer dynamics.",
        ],
        "inputs": {"xi": "1"},
        "parameters": {},
        "states": {},
        "equations": [
            {
                "name": "rho",
                "unit": "1",
                "expr": "xi*(3-xi*xi)/2",
                "anchor": {
                    "page": 1,
                    "start": start,
                    "end": end,
                    "sha256": sha(SOURCE_NOTE[start:end].encode()),
                },
            },
        ],
        "outputs": {"rho": "rho"},
        "updates": {},
    }
    compiled = algorithm_model.compile_model(spec, src)
    error = 0.0
    probes = np.linspace(-0.4, 0.4, 81)
    for i in probes:
        xi = float(np.clip(i / Ith, -1, 1))
        got = compiled.step({"xi": xi})["outputs"]["rho"]
        expected = math.copysign(1.0, i) if abs(i) >= Ith else xi * (3 - xi**2) / 2
        error = max(error, abs(got - expected))
    if error > 1e-14:
        raise RuntimeError("Cubic compiler parity regression")
    return {
        "probes": len(probes),
        "max_error": error,
        "spec": spec,
        "description": compiled.description,
    }


def render():
    if not __debug__:
        raise ValueError("Do not run this benchmark with Python assertions disabled")
    verify_native()
    fast, trace, smooth = replay_fast()
    slow, slow_trace = replay_slow()
    compiled = compiled_cubic_probe()
    stress_worse = sum(
        row["metrics"]["D_predict_cubic"]["rms_v"] > row["metrics"]["B_sample_linear"]["rms_v"]
        for row in fast["rows"]
    )
    smooth_better = sum(row["rms_B_C_D"][2] < row["rms_B_C_D"][0] for row in fast["smooth"])
    if (
        stress_worse != 36
        or smooth_better != 18
        or fast["native_half_steps"] + fast["smooth_native_half_steps"] != 7272
        or fast["trace_rows"] != 12888
        or fast["smooth_trace_rows"] != 4284
        or slow["trace_rows"] != 16000
    ):
        raise RuntimeError("Archived scoped contrast regression")
    report = {
        "schema": "oeal.zhao.observer-voltage-diagnostic/1",
        "doi": "10.3390/machines14091041",
        "source": "https://www.mdpi.com/2075-1702/14/9/1041",
        "reference_oeal_commit": BASE,
        "archived_witness_oeal_commit": ARCHIVE_BASE,
        "native_pins": {name: pin for name, (_, pin) in PINS.items()},
        "synthetic_fixture_only": True,
        "observer_voltage_input_only": True,
        "source_html_eq20_23_verified": True,
        "source_pdf_binary_verified": False,
        "native_held_intervals": fast["native_half_steps"] + fast["smooth_native_half_steps"],
        "observer_case_count": len(fast["rows"]) + len(fast["smooth"]),
        "stress_worse_count": stress_worse,
        "smooth_better_count": smooth_better,
        "fast": fast,
        "slow": slow,
        "cubic_compiler_probe": compiled,
        "actual_asmo_pll_verified": False,
        "author_waveforms_verified": False,
        "native_closed_loop_verified": False,
        "independent_hardware_verified": False,
        "scientific_acceptance": False,
        "scope": (
            "Native fixed-speed sensed-current plant and offline reconstructed observer voltage "
            "diagnostic, exact rotor angle. Future known PWM command to isolate timing. Smooth "
            "terminal hold separately constructed; discontinuous VSI stress retains failures. "
            "Slow ideal oracle residual and block-average comparator, not paper ASMO/PLL."
        ),
    }
    files = {
        "result.json": json_bytes(report),
        "trace.csv": trace.encode(),
        "smooth_trace.csv": smooth.encode(),
        "slow_trace.csv": slow_trace.encode(),
    }
    receipt = {
        "schema": "oeal.zhao.voltage-diagnostic-receipt/1",
        "artifacts": {name: {"bytes": len(raw), "sha256": sha(raw)} for name, raw in files.items()},
        "scope": report["scope"],
    }
    files["receipt.json"] = json_bytes(receipt)
    return files


def json_bytes(value):
    return (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()


def run(out, verify_only=False):
    out = Path(out)
    if not verify_only and (out.exists() or out.is_symlink()):
        raise ValueError("Output directory must be fresh")
    if verify_only and (not out.is_dir() or out.is_symlink()):
        raise ValueError("Missing or linked output directory")
    files = render()
    if verify_only:
        if {p.name for p in out.iterdir()} != set(files):
            raise ValueError("Unexpected receipt inventory")
        for name, expected in files.items():
            p = out / name
            if p.is_symlink() or not p.is_file() or p.read_bytes() != expected:
                raise ValueError(f"Receipt replay mismatch: {name}")
    else:
        with tempfile.TemporaryDirectory(dir=out.parent) as temp:
            stage = Path(temp) / "result"
            stage.mkdir()
            for name, raw in files.items():
                p = stage / name
                p.write_bytes(raw)
                if p.read_bytes() != raw:
                    raise RuntimeError(f"Staged bytes differ: {name}")
            if out.exists() or out.is_symlink():
                raise ValueError("Output directory must remain fresh")
            stage.rename(out)
    return json.loads(files["result.json"])


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--verify-only", action="store_true")
    args = parser.parse_args(argv)
    try:
        run(args.out, args.verify_only)
    except (OSError, ValueError, RuntimeError, AssertionError) as error:
        parser.exit(1, f"{error or 'Scoped numeric guard failed'}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

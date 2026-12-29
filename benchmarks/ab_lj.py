"""Conditional native probes. No controller registration or paper acceptance."""

import cmath
import math
from dataclasses import replace

import numpy as np

from benchmarks import jiang_inverse_binding as j
from benchmarks import lan_adc as adc
from benchmarks import lan_sweep as lan
from benchmarks.paper_replay_evidence import reviewed
from benchmarks.reproduce_hu_fscd import Case, advance_electrical
from oeal.algorithm_model import compile_model
from oeal.current_control import CurrentPIParameters, CurrentPIState, current_control_step
from oeal.foc import average_svpwm, decoupling_voltage
from oeal.models import PMSMState
from oeal.transforms import inverse_park


def _pulse(index, width):
    """Native prefix through six pairs plus two post-trigger ticks, no sweep."""
    voltage, starts = lan.timed_voltages(index, width)
    r, inductance, _, _ = adc.motor(index)
    case = Case(r, inductance, 0., lan.T, 1, 0)
    x = exact = np.zeros(2)
    decay = math.exp(-r*lan.T/inductance)
    rows = []
    for k, u in enumerate(voltage[:starts[-1]+3*width+2]):
        ab = average_svpwm(*u, lan.VDC)[:2]
        if ab != tuple(u):
            raise ValueError("pulse clipped")
        y = advance_electrical(case, lan.MOTORS[index], x, k*lan.T, *ab, 4)
        exact = decay*exact+(1-decay)*u/r
        rows.append([k*lan.T, *u, *x, *y, *exact])
        x = y
    return starts, np.asarray(rows)


def _lan():
    src = adc.source()
    model = compile_model(adc.specification(src), src)
    _, valid, _ = adc.events()
    traces, cases = {}, {}
    for index in lan.MOTORS:
        r, inductance, u1, u2 = adc.motor(index)
        for width in (1, 2):
            key = f"m{index}_{width*100}us"
            starts, raw = _pulse(index, width)
            traces[key] = [
                "time_s vd_v vq_v id_a iq_a next_d_a next_q_a exact_d_a exact_q_a".split(),
                *raw.tolist(),
            ]
            endpoint = float(np.max(abs(raw[:, 5:7]-raw[:, 7:9])))
            for lead in (-750, 750):
                if lead not in valid:
                    raise ValueError("trigger outside common window")
                name = f"{key}_{lead}"
                rows, _, d0, err = adc.native_samples(index, width, starts, raw, [lead]*2)
                if max(endpoint, err) > lan.NATIVE_TOL:
                    raise ValueError("native pulse differs from RL reference")
                data = np.asarray(rows).reshape(6, -1, 12)
                q = data[:, :, 10]
                # Causal FIR at n uses only n, n-1, n-2, including pre-pulse history.
                fir = (q[:, 2:]+2*q[:, 1:-1]+q[:, :-2])/4
                traces[name] = [
                    ("sample_s trigger_s vd_v vq_v id_a iq_a exact_d_a exact_q_a "
                     "adc_a_a adc_b_a adc_q_a in_window_1 fir_q_a").split(),
                    *[row+[float(fir[i, k-2]) if k >= 2 else None]
                      for i, block in enumerate(data.tolist()) for k, row in enumerate(block)],
                ]
                estimates = {}
                for tag, values in (("ideal", data[:, 2:-2, 5]), ("adc", q[:, 2:-2]),
                                    ("fir", fir[:, :-2])):
                    peaks = values.max(axis=1)
                    args = dict(u1=u1, u2=u2, h=width*lan.T, r=r, d0=d0)
                    means = dict(i1=float(peaks[:3].mean()), i2=float(peaks[3:].mean()))
                    lan.q_guard(args | means)
                    args.update(zip(("p1a", "p1b", "p1c", "p2a", "p2b", "p2c"),
                                    peaks.tolist(), strict=True))
                    value = model.step(args, model.initial_state)["outputs"]["Lq_est"]
                    ref = (u2-u1)*width*lan.T/(means["i2"]-means["i1"])
                    if abs(value-ref) > 1e-12:
                        raise ValueError("peak arithmetic disagreement")
                    estimates[tag] = dict(peaks_a=peaks.tolist(), estimate_h=value,
                                          bias_pct=100*(value/inductance-1),
                                          table_delta_uH=(value-adc.REPORTED[index])*1e6)
                cases[name] = dict(endpoint_error_a=endpoint, sample_error_a=err,
                                   lead_ticks=lead, estimates=estimates,
                                   peak_a=float(np.linalg.norm(raw[:, 5:7], axis=1).max()),
                                   rated_a=(7.07, 6.54)[index-1])
    loops = {}
    for index, motor in lan.MOTORS.items():
        trials = {f"m{index}_fixed": motor.d_inductance_h}
        trials.update({k: v["estimates"]["fir"]["estimate_h"] for k,v in cases.items()
                       if k.startswith(f"m{index}_")})
        for key, l0 in trials.items():
            r = motor.stator_resistance_ohm
            params = dict(gamma=.2, delay=lan.T, l0=l0, r=r)
            _, records, loops[key] = lan.closed(motor, params, 2000*l0, r/l0, 2000*r)
            traces[key+"_closed"] = [
                ("time_s old_integral_v new_integral_v prior_v command_v "
                 "exact_next_a native_next_a").split(),
                *records,
            ]
    return dict(doi=lan.DOI, prior="已有脉冲采样时序与非因果平滑诊断。",
                method="两电机锁轴，100/200 µs 脉冲；75 MHz 提前 ±750 拍，"
                       "比较理想、双分流量化和因果 FIR [1,2,1]/4 后取峰。每档三峰平均。"
                       "FIR 估计与标称 PI 沿用合成 d 轴 2000/s 及半拍延迟闭环。",
                pending="作者 ADC 与滤波未知。部分电流超额定，仅仿真，未准入。",
                metrics=dict(source_sha256=adc.SHA, cases=cases, loops=loops), traces=traces)


def _flow(m, w):
    """Parameterize round2_b.jiang's exact stationary hold for the actual plant."""
    from scipy.linalg import expm

    d, q, r = m.d_inductance_h, m.q_inductance_h, m.stator_resistance_ohm
    return expm(j.H*np.array([
        [-r/d, w*q/d, 1/d, 0, 0],
        [-w*d/q, -r/q, 0, 1/q, -w*m.flux_linkage_wb/q],
        [0, 0, 0, w, 0], [0, 0, -w, 0, 0], [0, 0, 0, 0, 0],
    ]))[:2]


def _constrained(matrix, target, limit):
    """Minimize next-current error over the voltage disk via the KKT multiplier."""
    raw = np.linalg.solve(matrix, target)
    if np.linalg.norm(raw) <= limit:
        return raw, raw
    gram, rhs = matrix.T@matrix, matrix.T@target
    low, high = 0., np.linalg.norm(rhs)/limit
    for _ in range(54):
        mid = (low+high)/2
        trial = np.linalg.solve(gram+mid*np.eye(2), rhs)
        if np.linalg.norm(trial) > limit:
            low = mid
        else:
            high = mid
    u = np.linalg.solve(gram+high*np.eye(2), rhs)
    if abs(np.linalg.norm(u)-limit) > 1e-8 or np.linalg.norm(gram@u-rhs+high*u) > 1e-10:
        raise ValueError("voltage disk solution failed KKT check")
    return raw, u


def _loop(model, motor, mode, rpm, bus):
    w = rpm*math.tau*j.POLE/60
    case = Case(j.R, j.LD, w/math.tau, j.H, 1, 0)
    nom, actual = _flow(j.MOTOR, w), _flow(motor, w)
    limit = bus/math.sqrt(3)
    pi = CurrentPIParameters(j.LD*1000, j.R*1000, j.LQ*1000, j.R*1000, limit, 15., 1000.)
    state, x, exact = CurrentPIState(), np.zeros(2), np.zeros(2)
    turn = cmath.exp(1j*w*j.H)
    emf = j.PSI*(turn-1)/j.H
    rows = [("t_s theta_e_rad id_a iq_a rd_a rq_a raw_d_v raw_q_v applied_d_v applied_q_v "
             "alpha_v beta_v next_d_a next_q_a exact_d_a exact_q_a limited_1 error_a").split()]
    for k in range(80):
        t = k*j.H
        ref = np.array([0., (0., 8., -8., 2.)[k//20]])
        if mode == "disk":
            raw, cmd = _constrained(nom[:, 2:4], ref-nom[:, :2]@x-nom[:, 4], limit)
        elif mode == "pi":
            fd, fq = decoupling_voltage(j.MOTOR, PMSMState(*x, w/j.POLE, w*t/j.POLE))
            out = current_control_step(
                pi, state, reference_d_a=ref[0], reference_q_a=ref[1],
                measured_d_a=x[0], measured_q_a=x[1], period_s=j.H,
                feedforward_d_v=fd, feedforward_q_v=fq)
            raw = (np.array([state.integral_d_v, state.integral_q_v])+[fd, fq]
                   +1000*(np.array([j.LD, j.LQ])+j.R*j.H)*(ref-x))
            cmd, state = np.array([out.vd_v, out.vq_v]), out.next_state
        else:
            target = complex(*ref)*turn
            sample = dict(id=float(x[0]), iq=float(x[1]), td=target.real, tq=target.imag,
                          ed=emf.real, eq=emf.imag)
            out = model.step(sample, model.initial_state)["outputs"]
            raw = np.array([out["ud"], out["uq"]])
            if mode == "printed":
                raw[1] += j.R*(x[0]-x[1])
            cmd = raw
        ab = average_svpwm(*inverse_park(*cmd, w*t), bus)[:2]
        applied = np.asarray(cmd)*min(1., limit/max(np.linalg.norm(cmd), 1e-30))
        exact = actual@np.r_[exact, applied, 1.]
        y = advance_electrical(case, motor, x, t, *ab, 32)
        rows.append([t, w*t, *x, *ref, *raw, *applied, *ab, *y, *exact,
                     int(np.linalg.norm(raw) > limit), np.linalg.norm(y-ref)])
        x = y
    a = np.array(rows[1:])
    err = np.linalg.norm(a[:, 12:14]-a[:, 14:16], axis=1).max()
    if not np.isfinite(a).all() or err > 1e-6:
        raise ValueError("independent hold replay mismatch")
    return [rows[0], *a.tolist()], dict(
        rms_next_a=float(np.sqrt(np.mean(a[:, -1]**2))), limited=int(sum(a[:, -2])),
        peak_a=float(np.linalg.norm(a[:, 12:14], axis=1).max()), replay_error_a=float(err))


def _jiang():
    sha = "cc9872ddfb29a4c0d767c95eafb8711f0e28512755f320706b4d17760ccce06e"
    src = reviewed(j.SOURCE, j.DOI+" independent correction", sha)
    model = compile_model(j.specification(src), src)
    mismatch = replace(j.MOTOR, stator_resistance_ohm=j.R*1.1,
                       d_inductance_h=j.LD*.95, q_inductance_h=j.LQ*1.05)
    traces, cases = {}, {}
    for tag, motor in (("nominal", j.MOTOR), ("mismatch", mismatch)):
        for rpm in (-370, 370):
            for mode in ("printed", "corrected", "disk", "pi"):
                name = f"{tag}_{rpm}rpm_{mode}"
                traces[name], cases[name] = _loop(model, motor, mode, rpm, 400.)
    return dict(doi=j.DOI, prior="已有单步反解与定子保持精确对照。",
                method="400 V、±370 rpm、500 µs 即时定子保持，比较印刷式、"
                       "修正式、独立电压圆约束最小二乘与固定 PI（1000/s）；"
                       "失配仅改植物 R +10%、Ld −5%、Lq +5%。矩阵指数回放实际电压。",
                pending="合成母线与给定转速，未含延迟补偿和完整论文策略；未准入。",
                metrics=dict(source_sha256=sha, cases=cases), traces=traces)


def run():
    return {"Lan": _lan(), "Jiang": _jiang()}

"""Offline A-group diagnostics. No bandwidth extrapolation or controller admission."""

import cmath
import math
from dataclasses import replace

import numpy as np

from benchmarks import fang_binding as fang
from benchmarks import yuan_pin_probe as pin
from benchmarks.fang_timing_limits import DOI
from oeal.algorithm_model import compile_model
from oeal.current_control import CurrentPIParameters, CurrentPIState, current_control_step
from oeal.transforms import inverse_park


def _response(step, period):
    # Difference the sampled step, keeping the physical two-tick response delay.
    impulse = np.diff(step)
    gain = abs(np.fft.rfft(impulse, 32768))
    frequency = np.fft.rfftfreq(32768, period)
    threshold = gain[0] / math.sqrt(2)
    hits = np.flatnonzero(gain <= threshold)
    cutoff = None
    if len(hits):
        k = int(hits[0])
        frac = (gain[k-1]-threshold)/(gain[k-1]-gain[k])
        cutoff = float(frequency[k-1]+frac*(frequency[k]-frequency[k-1]))
    return dict(cutoff_hz=cutoff, dc=float(gain[0]), min_gain=float(min(gain)),
                max_gain=float(max(gain)), threshold=float(threshold),
                last_100_impulse_l1=float(sum(abs(impulse[-100:]))))


def _fang():
    c = replace(fang.CONTROL, duration_s=.12)
    traces, metrics = {}, {}
    for sign in (1, -1):
        record = fang.probe(control=replace(c, iq_reference_a=sign*c.iq_reference_a))
        if record["status"] != "simulated":
            raise ValueError(record["reason"])
        for name, result in record["runs"].items():
            trace = result["trace"]
            key = f"{name}_{sign}"
            traces[key] = [dict(zip(trace["columns"], row, strict=True))
                           for row in trace["samples"]]
            metrics[key] = {k: v for k, v in result.items() if k != "trace"}
    for name in ("mfcc", "pi"):
        step = np.array([x["iq_a"]-y["iq_a"] for x, y in zip(
            traces[name+"_1"], traces[name+"_-1"], strict=True)])/(2*c.iq_reference_a)
        metrics[name] = _response(step, c.control_period_s)
    metrics.update(nyquist_hz=.5/c.control_period_s, pi_rate_per_s=c.bandwidth_per_s,
                   fit_status=("blocked_no_mfcc_crossing" if metrics["mfcc"]["cutoff_hz"]
                               is None else "requires_independent_fit"))
    return dict(doi=DOI, prior="已核固定 MFCC 递推，实际带宽是否可匹配仍待测。",
                method="500 rad/s、100 µs、9 mH、48 V，沿用原固定 PI 和发令角延迟一拍。"
                "±0.1 A 阶跃差消除启动项，归一化后差分，32768 点 FFT，"
                "取 q→q 幅值相对直流首次降至 1/√2 的线性插值频率。",
                pending="有限记录，无交点时不外推或宣称等带宽。原图、PWM 时序和准入待核。",
                metrics=metrics, traces=traces)


_COLUMNS = (
    "time_s theta_rad ref_d_a ref_q_a id_a iq_a raw_d_v raw_q_v sat_d_v sat_q_v "
    "voltage_limited res_d_v res_q_v u1_d_v u1_q_v stored_d_v stored_q_v I_d_v "
    "I_q_v N_d_v N_q_v junction_d_v junction_q_v held_alpha_v held_beta_v "
    "applied_d_v applied_q_v next_d_a next_q_a exact_d_a exact_q_a"
).split()


def _pi(w, level):
    case, initial, prev, _, _ = pin.equilibrium(w)
    y = pin.y
    g, b, h = case.substep()
    pi = CurrentPIParameters(y.L*2000, y.R*2000, y.L*2000, y.R*2000,
                             pin.LIMITS[level], 15., 2000.)
    ff = prev
    state = CurrentPIState()
    x = np.array([initial.real, initial.imag])
    z = initial
    rows = []
    for k in range(pin.TICKS):
        ref = 3. if pin.START <= k < pin.RELEASE else 1.
        out = current_control_step(pi, state, reference_d_a=0., reference_q_a=ref,
                                   measured_d_a=x[0], measured_q_a=x[1], period_s=y.T,
                                   feedforward_d_v=ff.real, feedforward_q_v=ff.imag)
        state = out.next_state
        held = inverse_park(prev.real, prev.imag, w*(k-1)*y.T)
        nxt = y.advance_electrical(case, y.MOTOR, x, k*y.T, *held, 16)
        z = g*z+(b*prev*cmath.exp(-1j*w*y.T)-h*1j*w*y.PSI)/y.L
        rows.append(dict(time_s=k*y.T, ref_a=ref, id_a=x[0], iq_a=x[1],
                         alpha_v=held[0], beta_v=held[1], command_d_v=out.vd_v,
                         command_q_v=out.vq_v, limited=int(out.voltage_limited),
                         next_d_a=nxt[0], next_q_a=nxt[1], replay_a=abs(complex(*nxt)-z)))
        x, prev = nxt, complex(out.vd_v, out.vq_v)
    return rows


def _yuan():
    src = pin.source()
    metrics, traces = {}, {}
    for w in (500., -500.):
        rotation = np.exp(1j*w*pin.T)
        for level in ("clear", "short"):
            tag = f"{int(w)}_{level}"
            pair = {}
            baseline = traces[tag+"_PI"] = _pi(w, level)
            metrics[tag+"_PI"] = dict(rate_per_s=2000, clipped=sum(x["limited"] for x in baseline),
                                      replay_a=max(x["replay_a"] for x in baseline))
            for mode in ("post", "junction"):
                model = compile_model(pin.specification(src, w, mode), src)
                _, a, _, summary = pin.simulate(model, w, mode, level)
                traces[tag+"_"+mode] = [dict(zip(_COLUMNS, row, strict=True))
                                        for row in a.tolist()]
                pair[mode] = a
                metrics[tag+"_"+mode] = {k: summary[k] for k in (
                    "clipped", "bus_v", "max_current_error_A", "max_voltage_error_V",
                    "release_settling_ticks", "status")}
            # Compare issue k with application k+1, never with the previous held voltage.
            p, j = pair["post"], pair["junction"]
            raw = p[:, 6]+1j*p[:, 7]
            sat = p[:, 8]+1j*p[:, 9]
            applied = p[:, 25]+1j*p[:, 26]
            residual = p[:, 11]+1j*p[:, 12]
            memory_gap = (p[:, 15]-j[:, 15])+1j*(p[:, 16]-j[:, 16])
            junction_gap = (p[:, 21]-j[:, 21])+1j*(p[:, 22]-j[:, 22])
            metrics[tag] = dict(
                max_current_gap_a=float(max(np.linalg.norm(p[:, 4:6]-j[:, 4:6], axis=1))),
                max_raw_gap_v=float(max(np.linalg.norm(p[:, 6:8]-j[:, 6:8], axis=1))),
                max_memory_gap_v=float(max(abs(memory_gap))),
                memory_identity_error_v=float(max(abs(memory_gap-residual))),
                junction_lag_error_v=float(max(abs(junction_gap[1:]-pin.SIG*residual[:-1]))),
                frame_error_v=float(max(abs((sat-raw)/rotation**2-residual))),
                missing_rotation_error_v=float(max(abs(sat-raw-residual))),
                hold_error_v=float(max(abs(applied[1:]*rotation-sat[:-1]))),
                wrong_tick_error_v=float(max(abs(applied[1:]*rotation-sat[1:]))))
    return dict(doi=pin.y.DOI, prior="PIN 限幅后两种状态实现可能产生相同外部波形。",
                method="±500 rad/s，100 µs，1→3→1 A，比较标称母线与低母线工况。"
                "检查残差反旋转 2ωT、存储差 r[k]、节点差 σr[k−1] 及下一拍施加角。"
                "另以漏旋转和错一拍为负对照。",
                pending="作者限幅器、内部状态与反馈时序未确认，不能从外部波形唯一认定。",
                metrics=metrics, traces=traces)


def run():
    return {"Fang": _fang(), "Yuan": _yuan()}

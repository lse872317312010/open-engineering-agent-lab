"""Conditional dual-slot feedback and delayed RST, using existing OEAL fixtures."""

import cmath
import math
from dataclasses import replace

import numpy as np

from benchmarks import reproduce_hu_fscd as hu
from benchmarks import wang_rst_binding as wang
from oeal.algorithm_model import compile_model
from oeal.current_control import (
    CurrentPIParameters,
    CurrentPIState,
    current_control_step,
    radial_limit,
)
from oeal.foc import average_svpwm
from oeal.models import MotorParameters
from oeal.paper_source import ingest_source


def _trial(case, motor, mode, bus, ratio, tune, model=None):
    # Hu: two subslots, one delayed. Wang: one slot, full sample delay.
    dual = case.n == 2
    actual = replace(case, inductance=case.inductance * ratio)
    plant = replace(motor, d_inductance_h=actual.inductance, q_inductance_h=actual.inductance)
    feed = 1j * case.w * motor.flux_linkage_wb
    g, h, emf = actual.substep()
    if dual:
        G, p1, p2, (a, b, c, d) = hu.paper_parts(case, True)
        gain = hu.K * case.inductance / hu.paper_normalizer(p1, p2)
        _, hn, en = case.substep()
        ff = feed * en / hn
        prev = v = 0j
    else:
        _, bn, cn, *_ = wang.coefficients(case.electrical_hz, 2)
        ff = -cn / bn
        state = model.initial_state
    limit = bus / math.sqrt(3)
    rows = []
    summary = dict(mode=mode, bus_v=bus, electrical_hz=case.electrical_hz,
                   period_s=case.ts, nominal_L_h=case.inductance, actual_L_h=actual.inductance,
                   limit_v=limit, required_equilibrium_v=abs(ff), pi_tune_per_s=tune)
    if abs(ff) >= limit:
        return summary | dict(status="blocked_equilibrium", accepted_ticks=0), rows

    kp, ki = case.inductance * tune, case.resistance * tune
    pi = CurrentPIParameters(kp, ki, kp, ki, limit, 20., tune)
    pi_state = CurrentPIState()
    native = np.zeros(2)
    exact = 0j
    delayed = ff if dual else ff * cmath.exp(-1j * case.w * case.ts)
    error = peak = mismatch = split = 0.
    ticks = hu.N_TICKS if dual else 300
    for k in range(ticks):
        i = complex(*native)
        t = k * case.ts
        ref = (1j * hu.TARGET_A if k >= hu.START else 0j) if dual else wang.reference(k)
        limited = False
        if mode == "PI":
            f = ff + 1j * case.w * case.inductance * i
            out = current_control_step(
                pi, pi_state, reference_d_a=ref.real, reference_q_a=ref.imag,
                measured_d_a=i.real, measured_q_a=i.imag, period_s=case.ts,
                feedforward_d_v=f.real, feedforward_q_v=f.imag,
            )
            limited = out.voltage_limited or out.current_reference_limited
            pi_state = out.next_state
            u = complex(out.vd_v, out.vq_v)
            commands = (u, u) if dual else (u,)
        elif dual:
            e = ref - i
            new = v + gain * (e - G * prev)
            # Independent synthetic hypothesis only, no author AR binding.
            bias = ff - (.3 * i if mode == "synthetic_AR" else 0j)
            commands = (bias + a * new + b * v, bias + c * new + d * v)
            prev, v = e, new
        else:
            out = model.step(dict(rd=ref.real, rq=ref.imag, id=i.real, iq=i.imag), state)
            state = out["state"]
            commands = (ff + complex(out["outputs"]["cmdd"], out["outputs"]["cmdq"]),)
        peak = max(peak, *map(abs, commands))
        if limited or peak >= limit:
            return summary | dict(status="blocked_limit", accepted_ticks=k,
                                  rejected_tick=k, peak_output_v=peak), rows
        error += abs(ref - i)**2
        row = dict(time_s=t, ref_d_a=ref.real, ref_q_a=ref.imag, id_a=i.real, iq_a=i.imag,
                   exact_d_a=exact.real, exact_q_a=exact.imag)
        for j, cmd in enumerate(commands):
            row[f"u{j+1}_d_v"], row[f"u{j+1}_q_v"] = cmd.real, cmd.imag
        if dual:
            split = max(split, abs(commands[0] - commands[1]))
        for j, cmd in enumerate(commands):
            at = t + j * case.h
            angle = cmath.exp(1j * case.w * at)
            # Hu stores dq until application. Wang stores stationary voltage at issue.
            held = delayed * angle if dual else delayed
            delayed = cmd if dual else cmd * angle
            alpha, beta, _ = average_svpwm(held.real, held.imag, bus)
            row[f"slot{j}_alpha_v"], row[f"slot{j}_beta_v"] = alpha, beta
            native = hu.advance_electrical(actual, plant, native, at, alpha, beta, 12)
            exact = g * exact + (h * held / angle - emf * feed) / actual.inductance
            mismatch = max(mismatch, abs(complex(*native) - exact))
        rows.append(row)
    summary.update(status="bounded", accepted_ticks=ticks, rms_dq_a=math.sqrt(error/ticks),
                   max_native_exact_a=mismatch, voltage_margin_v=limit-peak)
    if dual:
        summary["max_u1_minus_u2_v"] = split
    return summary, rows


def _ar_trial(alpha, scale, jump):
    """Hu accepted manuscript pp. 4, 6–9. SPMSM only, n=2, m=1, y=1.

    Eqs. 18,20,22–25. Phi has seconds in OEAL Eq. 6. Represent feedback
    in the current recurrence as Phi * RA / L. Also retain the as-printed
    numeric product as a diagnostic, with no SI consistency claim.
    """
    case = hu.Case(.57, .00375, 125., .0001, 2, 1)
    motor = MotorParameters(.57, .00375, .00375, .03, 5, .002)
    G, p1, p2, (a, b, c, _) = hu.paper_parts(case, True)
    gain = .3 * case.inductance / hu.paper_normalizer(p1, p2)
    eta = -(case.n + 2*case.m - 1)/2
    ra = alpha * cmath.exp(1j*eta*case.w*case.h) * case.inductance
    feedback = ra / scale
    g, h, emf = case.substep()
    feed = 1j * case.w * motor.flux_linkage_wb
    equilibrium = feed * emf / h
    state = np.zeros(2)
    limit = 300 / math.sqrt(3)
    delayed = u2 = equilibrium
    exact = old_i = e1 = e2 = memory = residual = 0j
    rows = []
    maximum = disagreement = split = 0.
    clips = 0
    for k in range(160):
        i = complex(*state)
        ref = 1j*jump if 10 <= k < 110 else 0j
        e = ref-i
        dv = gain*(e+(p1*feedback-G)*e1+p2*feedback*e2)
        raw2 = u2 + c*dv - ra*(i-old_i)
        raw1 = raw2 - b*dv
        # Independent positional Eq. 18 with accumulated Eq. 24 clipping residual.
        next_memory = memory + gain*(e-G*e1) + gain*feedback*(p1*e1+p2*e2)
        bias = equilibrium + residual - ra*i
        disagreement = max(disagreement, abs(raw1-(bias+a*next_memory+b*memory)),
                           abs(raw2-(bias+c*next_memory)))
        u1, u2 = (complex(*radial_limit(u.real, u.imag, limit)) for u in (raw1, raw2))
        clips += int(u1 != raw1 or u2 != raw2)
        residual += u2-raw2
        old_i, e2, e1, memory = i, e1, e, next_memory
        split = max(split, abs(u1-u2))
        # Short virtual q-axis disturbance in issued words, outside the integral.
        disturbance = 20j if 60 <= k < 80 and jump == 1 else 0j
        row = dict(time_s=k*case.ts, ref_q_a=ref.imag, id_a=i.real, iq_a=i.imag,
                   raw1_d_v=raw1.real, raw1_q_v=raw1.imag, raw2_d_v=raw2.real,
                   raw2_q_v=raw2.imag, stored2_d_v=u2.real, stored2_q_v=u2.imag)
        for j, cmd in enumerate((u1+disturbance, u2+disturbance)):
            if abs(cmd) > limit+1e-10:
                raise ValueError("disturbance outside bus")
            row[f"u{j+1}_d_v"], row[f"u{j+1}_q_v"] = cmd.real, cmd.imag
            at = k*case.ts + j*case.h
            held = delayed * cmath.exp(1j*case.w*at)
            alpha_v, beta_v, _ = average_svpwm(held.real, held.imag, 300.)
            row[f"slot{j}_alpha_v"], row[f"slot{j}_beta_v"] = alpha_v, beta_v
            state = hu.advance_electrical(case, motor, state, at, alpha_v, beta_v, 12)
            exact = g*exact + (h*delayed-emf*feed)/case.inductance
            maximum = max(maximum, abs(complex(*state)-exact))
            delayed = cmd
        rows.append(row)
    return dict(period_s=case.ts, electrical_hz=case.electrical_hz, mode="incremental",
                alpha_per_s=alpha, eta=eta, phi_divisor=scale, step_a=jump, clipped=clips,
                max_native_exact_a=maximum, max_u1_minus_u2_v=split, eq18_vs_24_v=disagreement,
                window_iae_as=case.ts*sum(abs(complex(r["id_a"], r["iq_a"]-jump))
                                         for r in rows[60:100])), rows


def run():
    hm, ht, wm, wt = {}, {}, {}, {}
    case = hu.Case(.3, .0008, 7000 * 10 / 60, 50e-6, 2, 1)
    motor = MotorParameters(.3, .0008, .0008, hu.TARGET_FLUX_WB, 10, .002)
    f = hu.frequency_grid(case.ts)
    q = hu.closed_paper(hu.paper_loop(case, f, True))[:, 1, 1]
    tune = hu.match_pi(case, hu.crossing(f, q, 1 / math.sqrt(2))[0])
    for ratio in (.7, 1., 1.3):
        for mode in ("PI", "dual", "synthetic_AR"):
            key = f"{mode}_L{ratio}"
            hm[key], ht[key] = _trial(case, motor, mode, hu.TARGET_BUS_V, ratio, tune)
    for key, alpha, scale, jump in (
        ("eq_zero", 0., .00375, 1.), ("eq_literal", .1, 1., 1.),
        ("eq_si", .1, .00375, 1.), ("eq_normalized", 1000., .00375, 1.),
        ("eq_clip", 1000., .00375, 18.),
    ):
        hm[key], ht[key] = _ar_trial(alpha, scale, jump)
    source = ingest_source(wang.SOURCE, citation=wang.DOI, source_kind="transcription")
    for hz in (50, 200):
        case = hu.Case(wang.RS, wang.L, hz, wang.H, 1, 1)
        model = compile_model(wang.specification(source, hz, 2), source)
        for bus, ratios in ((48, (1.,)), (400, (.7, 1., 1.3)), (60, (1.,))):
            for ratio in ratios:
                for mode in ("PI", "RST2"):
                    key = f"{hz}Hz_{bus}V_{mode}_L{ratio}"
                    wm[key], wt[key] = _trial(case, wang.MOTOR, mode, bus, ratio, 1000., model)
    return {
        "Hu": dict(doi=hu.DOI, prior="已有双指令 1-DOF 和全延迟端点，作者 AR 未核实。",
                   method="合成 48 V 关节，"
                          "双指令分别叠加 −0.3 Ω·i[k]，对照无附加反馈与标称等带宽 PI。"
                          "每拍起点采样，子段 0、1 按施加角依次使用上一拍 u2 和本拍 u1。"
                          "名义平衡前馈与增益固定，扫描真实电感，逐子段核对闭式电流。",
                   parameters=dict(
                       source="https://ira.lib.polyu.edu.hk/bitstream/10397/116302/1/"
                              "Hu_Digital_Current_Control.pdf",
                       pages="4,6–9: Eq 6, 18, 20–25, Table I", n=2, m=1, K=.3,
                       fixture="eq_* only: 300 V, 125 Hz, 50 us halves, 0.03 Wb synthetic",
                       conventions="eta=-1.5 assumed for dual, alpha=0.1/s or 0.1/Ts. "
                                   "Eq 18 printed numeric vs Phi/L. 18 A synthetic clip stress."),
                   pending="接受稿已核。双更新角、增益归一化、磁链及限压实现仍为条件假设。",
                   metrics=hm, traces=ht),
        "Wang": dict(doi=wang.DOI, prior="已有 400 V 名义扰动见证，48 V 平衡电压不足。",
                     method="设计 2 与固定 PI（1000 s⁻¹）共用名义平衡前馈与混合轴阶跃。"
                            "拍首采样，u1 按指令角转静止系，slot0 施加上一拍电压。"
                            "合成 48/60/400 V 分别核查平衡、瞬态与电感失配。"
                            "限幅即停，空轨迹表示零拍。",
                     pending="真实母线、抗饱和与作者波形待核。400 V 结果不能替代 48 V。",
                     metrics=wm, traces=wt),
    }

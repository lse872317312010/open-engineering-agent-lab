"""Predefined motor-referred windows and explicitly paired comparisons."""
import math

import numpy as np

from . import drive as d
from .reference import peak, schedule

LABELS = {
    "motor_rms_rad_s": ["电机速度误差 RMS", "rad/s"],
    "output_rms_rad_s": ["折算输出速度误差 RMS", "rad/s"],
    "position_rms_rad": ["电机位置误差 RMS", "rad"],
    "slip_rms_rad_s": ["轴相对速度 RMS", "rad/s"],
    "twist_span_rad": ["折算扭角峰峰值", "rad"],
    "load_peak_rad_s": ["加载窗输出峰差", "rad/s"],
    "current_limited_ticks": ["限流拍数", "50 µs"],
    "voltage_limited_ticks": ["限压拍数", "50 µs"],
}
EDGE, RELEASE = d.ON*d.STRIDE, d.OFF*d.STRIDE
TAIL = round(.05/d.TS)


def rms(x):
    return float(np.sqrt(np.mean(x*x)))


def equilibrium(c):
    # Necessary DC command budgets at 25 C and id=0. Limits do not cap actual current.
    q = c.load/d.KT
    v = math.hypot(70*.0008*q, .3*q+70*.03)
    limit = c.bus/math.sqrt(3)
    # At omega_m=10, |v|² = (70 L iq)² + (R iq + 70 psi)².
    a, b = (.0008*70)**2+.3**2, .3*2.1
    qmax = ((math.sqrt(b*b+a*(limit**2-2.1**2))-b)/a if limit >= 2.1 else None)
    # At fixed opposing q, solve the same circle for the positive motor-speed root.
    alpha, beta = (.0008*q)**2+.03**2, .3*q*.03
    max_speed = ((math.sqrt(beta**2+alpha*(limit**2-(.3*q)**2))-beta)/(7*alpha)
                 if limit >= .3*q and q <= c.amps else None)
    return dict(needed_a=q, torque_cap_nm=c.amps*d.KT, torque_margin_nm=c.amps*d.KT-c.load,
                max_speed_rad_s=max_speed,
                max_opposing_nm=d.KT*min(c.amps, qmax) if qmax is not None else None,
                needed_v=v, voltage_margin_v=c.bus/math.sqrt(3)-v,
                current_possible=q <= c.amps, voltage_possible=v <= c.bus/math.sqrt(3))


def signals(raw):
    t, _, _, theta, wm, output, wl = raw[:, :7].T
    angle, ref, _ = schedule(t)
    return theta-angle, wm-ref, d.N*wl-ref, wm-d.N*wl, theta-d.N*output


def scores(raw):
    """Common horizon for matched pairs. No load metric before the loading window."""
    pos, motor, load, slip, twist = signals(raw)
    return dict(motor_rms_rad_s=rms(motor), output_rms_rad_s=rms(load),
                position_rms_rad=rms(pos), slip_rms_rad_s=rms(slip),
                twist_span_rad=float(np.ptp(twist)),
                load_peak_rad_s=peak(load[EDGE:RELEASE]) if len(raw) >= RELEASE else None,
                current_limited_ticks=int(sum(raw[:, -2])),
                voltage_limited_ticks=int(sum(raw[:, -1])))


def summarize(case, law, raw, outer, stop):
    result = scores(raw)
    pos, motor, load, slip, twist = signals(raw)
    eq = equilibrium(d.CASES[case])
    bad = [] if stop == "completed" else [stop]
    result.update(peak_current_a=peak(np.hypot(raw[:, 1], raw[:, 2])),
                  peak_electromagnetic_nm=peak(raw[:, 12]), peak_request_nm=peak(outer[:, 14]),
                  peak_integral_nm=peak(outer[:, 13]), frozen_frames=int(sum(1-outer[:, 16])))
    if not bad:
        if not eq["current_possible"]:
            bad.append("steady_current_shortfall")
        if not eq["voltage_possible"]:
            bad.append("steady_voltage_shortfall")
        joint_error = np.maximum(abs(motor), abs(load))
        tail = peak(joint_error[-TAIL:])
        if tail > .5:
            bad.append("speed_tail")
        if law in d.PAPERS["liu"]+d.PROBES["liu"] and peak(pos[-TAIL:]) > .05:
            bad.append("position_tail")
        outside = np.flatnonzero(joint_error[RELEASE:] > .5)
        last = int(outside[-1])+1 if len(outside) else 0
        sl = slice(EDGE, RELEASE)
        free = math.sqrt(d.K*(1/d.JM+1/d.JL))
        released = twist[RELEASE:]
        mode = 2*abs(np.mean((released-released.mean())
                             *np.exp(-1j*free*raw[RELEASE:, 0])))
        result.update(release_mode_projection_rad=float(mode), free_mode_hz=free/math.tau,
                      tail_speed_peak_rad_s=tail, tail_position_peak_rad=peak(pos[-TAIL:]),
                      start_motor_peak_rad_s=peak(motor[:EDGE]),
                      loaded_motor_peak_rad_s=peak(motor[sl]),
                      loaded_output_rms_rad_s=rms(load[sl]),
                      loaded_slip_rms_rad_s=rms(slip[sl]),
                      loaded_twist_span_rad=float(np.ptp(twist[sl])),
                      loaded_shaft_ripple_rms_nm=rms(raw[sl, 10]/d.N-d.CASES[case].load),
                      release_joint_peak_rad_s=peak(joint_error[RELEASE:]),
                      release_return_s=last*d.TS if tail <= .5 else None)
        if law in d.PAPERS["liu"]+d.PROBES["liu"]:
            result["peak_shaft_disturbance_rate_rad_s3"] = peak(d.K*slip/d.JM)
    return dict(metrics=result, feasibility=eq, failures=bad, outcome=(
        bad[0] if bad else "tail_after_clipping" if np.any(raw[:, -2:]) else "tail_in_band"))


def pairs(case, law, raw, peer):
    """Intervention pairs differ only in load or the outer conditional-integration gate."""
    if case == "nominal" and law in sum(d.PAPERS.values(), ()):
        d.require(np.array_equal(raw[:EDGE], peer[:EDGE]), "changed pre-load trajectory")
        sl = slice(EDGE, RELEASE)
        delta = raw[sl]-peer[sl]
        return dict(unloaded_control="unloaded_"+law,
                    motor_effect_peak_rad_s=peak(delta[:, 4]),
                    output_effect_peak_rad_s=d.N*peak(delta[:, 6]),
                    slip_effect_rms_rad_s=rms(delta[:, 4]-d.N*delta[:, 6]),
                    twist_effect_span_rad=float(np.ptp(delta[:, 3]-d.N*delta[:, 5])))
    if case == "limited":
        clipped = np.flatnonzero(raw[:, -2])
        first = int(clipped[0])+1 if len(clipped) else len(raw)
        d.require(np.array_equal(raw[:first], peer[:first]), "pre-saturation difference")
        on, off = scores(raw), scores(peer)
        return dict(outer_freeze_off="windup_"+law, common_prefix_ticks=first,
                    on_minus_off_rms={k: on[k]-off[k]
                                     for k in ("motor_rms_rad_s", "output_rms_rad_s",
                                               "slip_rms_rad_s", "position_rms_rad")})
    return {}

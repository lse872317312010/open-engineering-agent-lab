"""Independent sensor, command, timing, bounds and reference checks for closed Wang cases."""

import math

import numpy as np
import wang_loop as w

from benchmarks.track_e import wang
from oeal.multiphysics import joint_terms


def rms(a):
    return float(np.sqrt(np.mean(np.square(a))))


def inspect(data):
    x, y = data["inner"], data["outer"]
    law, rpm = w.LAWS[data["law"]], data["rpm"]
    ticks = np.arange(len(x))
    read = np.arange(w.FIRST_READ, len(x), w.FRAME)
    cap = read-w.FIRST_READ
    rotor = x[cap]
    w.require(np.isfinite(x).all() and np.isfinite(y).all()
              and y.shape == (len(read), len(w.OUTER)+(0 if law.feed == "bypass" else len(w.ADRC)))
              and x.shape[1] == len(w.INNER), "layout")
    np.testing.assert_array_equal(x[:, 0], ticks*w.TS)
    np.testing.assert_array_equal(y[:, 0], read*w.TS)
    np.testing.assert_array_equal(y[:, 1], rotor[:, 0])
    np.testing.assert_array_equal(y[:, 2], y[:, 1]+wang.LINK_S)
    w.require(np.all((y[:, 2] <= y[:, 0]) & (y[:, 0]-w.TS < y[:, 2])), "causality")
    np.testing.assert_array_equal(x[:, 12], np.where(ticks < w.LOAD_TICK, 0., w.LOAD))
    np.testing.assert_array_equal(y[:, 3], np.where(cap < w.START, 0., rpm*math.tau/60))
    # Critically damped tracking differentiator for a target step accepted on first read.
    tau = np.maximum(y[:, 0]-(w.START+w.FIRST_READ)*w.TS, 0.)
    decay = np.exp(-w.TD*tau)
    speed_defect = w.peak(y[:, 4]-y[:, 3]*(1.-(1+w.TD*tau)*decay))
    accel_defect = w.peak(y[:, 5]-y[:, 3]*w.TD**2*tau*decay)
    w.require(speed_defect < 1e-5 and accel_defect < .002, "TD reference mismatch")
    # Recover both channels and their backward differences independently.
    code = np.rint(rotor[:, [3, 5]]/wang.PITCH)*wang.PITCH
    np.testing.assert_array_equal(code, y[:, 6:8])
    residual = code[:, 0]-wang.N*code[:, 1]
    vel = np.diff(residual, prepend=0.)/w.H
    acc = np.diff(vel, prepend=0.)/w.H
    secant = np.diff(code[:, 0], prepend=0.)/w.H
    np.testing.assert_array_equal(np.column_stack((residual, vel, acc, secant)), y[:, 8:12])
    np.testing.assert_array_equal(y[:, 12], x[read, 4])
    tracking = y[:, 4]-y[:, 13]
    np.testing.assert_array_equal(tracking, y[:, 14])
    pi = w.KP*tracking+w.KI*y[:, 15]
    np.testing.assert_array_equal(pi, y[:, 16])
    drive = pi
    if law.feed != "bypass":
        z3, f, oracle = y[:, 22], y[:, 24], y[:, 25]
        np.testing.assert_array_equal(y[:, 13], y[:, 21])
        np.testing.assert_array_equal(y[:, 23], law.innovation*(y[:, 20]-code[:, 0]))
        np.testing.assert_array_equal(f, w.MU*acc+w.DAMP*vel)
        # Independent torque balance with the native transmission Jacobian and dissipative torque.
        a, _, _, shaft = np.array([joint_terms(row, w.JOINT) for row in rotor[:, 3:7]]).T
        ff = (w.MOTOR_FIX.viscous_friction_nms*rotor[:, 4]
              + w.JOINT.motor_coulomb_nm*np.tanh(rotor[:, 4]/w.JOINT.friction_smoothing_rad_s))
        np.testing.assert_allclose(oracle+f, -w.B0*(a*shaft+ff), rtol=0, atol=1e-9)
        estimate = oracle if law.feed == "oracle" else z3
        np.testing.assert_array_equal(y[:, 26], estimate)
        np.testing.assert_array_equal(y[:, 27], f if law.feed == "vibration" else estimate)
        drive = pi + law.feedforward*(y[:, 5]-estimate-f)
    else:
        np.testing.assert_array_equal(y[:, 13], secant)
    np.testing.assert_allclose(y[:, 17]*w.B0, drive, rtol=2e-14, atol=1e-10)
    np.testing.assert_allclose(y[:, 18], x[read, 10]*w.KT, rtol=0., atol=1e-13)
    # q requests remain active for 20 full PI ticks except at initial and final boundaries.
    latest = np.searchsorted(read, ticks, side="right")-1
    q = np.where(latest >= 0, y[latest, 17]/w.KT, 0.)
    limit = w.CONTROL.current_limit_a
    np.testing.assert_allclose(x[:, 10], np.clip(q, -limit, limit), rtol=0., atol=1e-12)
    np.testing.assert_array_equal(x[:, 15], np.abs(q) > limit)
    enabled = ~((x[read, 15] > 0) & ((y[:, 17]-y[:, 18])*tracking > 0))
    np.testing.assert_array_equal(y[:, 19], enabled)
    np.testing.assert_allclose(x[:, 11], w.KT*x[:, 2], rtol=2e-15, atol=1e-14)
    held = np.hypot(x[:, 13], x[:, 14])
    vmax = w.CONTROL.vdc_v/math.sqrt(3)
    w.require(w.peak(held) <= vmax+1e-12 and held[0] == 0., "stationary voltage limit")
    if np.any(x[:-1, 16]):
        np.testing.assert_allclose(held[1:][x[:-1, 16] == 1], vmax, atol=1e-12, rtol=0)
    zoh = dict(zip(("ref_rad_s", "ref_accel_rad_s2", "z1_rad", "z2_rad_s",
                    "z3_rad_s2", "integral_rad"), map(float, data["zoh_error"]), strict=True))
    w.require(max(zoh.values()) < .02, "controller step vs independent matrix exponential")
    mismatch = w.peak(y[:, 13]-y[:, 12])
    if data["status"] == "observer_guard":
        w.require(len(x) == read[-1]+1 and mismatch > w.RATED
                  and np.all(np.abs(y[:-1, 13]-y[:-1, 12]) <= w.RATED), "guard crossing")
    else:
        w.require(len(x) == w.TICKS and mismatch <= w.RATED, "horizon or speed error")
    # An angle captured at the read instead of the beginning of the frame is a negative control.
    shifted = np.rint(x[read, 3]/wang.PITCH)*wang.PITCH
    bad_stamp = w.peak(shifted-y[:, 6])
    inverse = w.peak(code[:, 0]-code[:, 1]/wang.N-residual)
    w.require(bad_stamp > wang.PITCH and inverse > 1e-4, "negative checks lost sensitivity")
    return dict(td_speed_rad_s=speed_defect, td_accel_rad_s2=accel_defect,
                local_rk4_vs_expm=zoh, negative_late_capture_rad=bad_stamp,
                negative_inverse_ratio_rad=inverse)


def metrics(data):
    x, y = data["inner"], data["outer"]
    rms_e = rms(y[:, 4]-y[:, 12])
    true_angle = x[:, 3]-wang.N*x[:, 5]
    return dict(
        inner_ticks=len(x), outer_ticks=len(y), end_time_s=float(len(x)*w.TS),
        rms_ref_speed_error_rad_s=rms_e, rms_command_speed_error_rad_s=rms(y[:, 3]-y[:, 12]),
        peak_abs_ref_speed_error_rad_s=w.peak(y[:, 4]-y[:, 12]),
        end_motor_rad_s=float(data["terminal"][3]), end_output_rad_s=float(data["terminal"][5]),
        peak_abs_feedback_error_rad_s=w.peak(y[:, 13]-y[:, 12]),
        peak_abs_true_e_rad=w.peak(true_angle), rms_true_e_rad=rms(true_angle),
        peak_abs_torque_request_nm=w.peak(y[:, 17]), peak_abs_torque_accepted_nm=w.peak(y[:, 18]),
        peak_abs_torque_actual_nm=w.peak(x[:, 11]), peak_abs_iq_a=w.peak(x[:, 2]),
        peak_abs_iq_ref_a=w.peak(x[:, 10]), peak_abs_held_v=w.peak(np.hypot(x[:, 13], x[:, 14])),
        current_limited_ticks=int(x[:, 15].sum()), voltage_limited_ticks=int(x[:, 16].sum()),
        integral_frozen_frames=int(np.sum(y[:, 19] == 0.)),
        peak_winding_c=float(x[:, 7].max()), reached_load_step=bool(np.any(x[:, 12] > 0)),
    )


def paired(case, baseline):
    # Compare only the common prefix. In particular no silent padding after observer divergence.
    a, b = case["outer"], baseline["outer"]
    n = min(len(a), len(b))
    np.testing.assert_array_equal(a[:n, :6], b[:n, :6])
    k = min(len(case["inner"]), len(baseline["inner"]))
    np.testing.assert_array_equal(case["inner"][:k, 12], baseline["inner"][:k, 12])
    return dict(reference=f"pi_{case['rpm']}", common_outer_ticks=n,
                full_horizon=(len(a) == len(b) and k == w.TICKS),
                case_rms_rad_s=rms(a[:n, 4]-a[:n, 12]),
                reference_rms_rad_s=rms(b[:n, 4]-b[:n, 12]))

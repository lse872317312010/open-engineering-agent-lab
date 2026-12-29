"""Checks on actual logged SI channels, plus the per-run signal graph."""

import math

import numpy as np
from kahsay_loop import (
    CONFIG,
    CURRENT,
    DURATION,
    INNER,
    LOAD_AT,
    OMEGA,
    OUTER,
    PLANT,
    SPEED_DT,
    THERMAL,
    TORQUE,
    parameters,
)

from benchmarks.track_e import evidence
from benchmarks.track_e import kahsay as k
from oeal.model_view import _node, _param

STRIDE = round(SPEED_DT/CONFIG.control_period_s)


def require(ok, message):
    if not ok:
        raise ValueError(message)


def peak(x):
    return float(np.max(np.abs(x)))


def mae(x):
    return float(np.mean(np.abs(x)))


def observer_error(data, drawn):
    # The previous sensor pair is held while the observer predicts one step.
    # Expand the affine equations to RK4's exact matrix polynomial for this check.
    q1, q2, q3 = k.corrections()
    a = np.zeros((5, 5))
    a[0] = [-q1/k.T1, -1/k.T1, 0., q1/k.T1, 0. if drawn else 1/k.T1]
    a[1] = [-q2, 0., 1., q2, float(drawn)]
    a[2] = [-q3, 0., 0., q3, 0.]
    h = SPEED_DT*a
    transition = sum(np.linalg.matrix_power(h, j)/math.factorial(j) for j in range(5))
    z = np.column_stack([
        data["est_speed_rad_s"]/OMEGA, data["est_shaft_nm"]/TORQUE,
        data["rate_term_nm"]/(TORQUE*k.F7[3]), data["motor_speed_rad_s"]/OMEGA,
        data["motor_torque_nm"]/TORQUE,
    ])
    return np.max(abs(z[1:, :3] - z[:-1] @ transition[:3].T), axis=0)


def audit(case, outer, inner):
    spec = parameters(case)
    kt, dt = spec["torque_constant_nm_per_a"], CONFIG.control_period_s
    n = round(DURATION/dt)
    require(inner.shape == (n+1, len(INNER)) and outer.shape == (n//STRIDE+1, len(OUTER)),
            "invalid state or clock layout")
    require(np.isfinite(inner).all() and np.isfinite(outer).all(), "nonfinite data")
    np.testing.assert_array_equal(inner[::STRIDE], outer[:, :len(INNER)])
    inp = dict(zip(INNER, inner.T, strict=True))
    data = dict(zip(OUTER, outer.T, strict=True))
    np.testing.assert_array_equal(inp["time_s"], np.arange(n+1)*dt)
    load = k.LOAD*TORQUE*(np.arange(n+1) >= round(LOAD_AT/dt))
    np.testing.assert_array_equal(inp["load_nm"], load)
    iq_ref = np.clip(inp["iq_request_a"], -case.current_limit_a, case.current_limit_a)
    np.testing.assert_array_equal(iq_ref, inp["iq_reference_a"])
    np.testing.assert_array_equal(iq_ref != inp["iq_request_a"], inp["current_limited"])
    np.testing.assert_array_equal(inp["iq_request_a"][:-1],
                                  np.repeat(data["iq_request_a"][:-1], STRIDE))
    vlim = case.bus_v/math.sqrt(3.)
    mv = np.hypot(inp["vd_v"], inp["vq_v"])
    require(peak(mv) <= vlim + 1e-11, "voltage cap")
    # Every applied stationary voltage must be the previous command. Terminal
    # row carries the last hold and never consumes a pending command.
    require(inp["alpha_v"][0] == inp["beta_v"][0] == 0., "nonzero initial voltage")
    command = (inp["vd_v"]+1j*inp["vq_v"])*np.exp(
        1j*spec["motor"]["pole_pairs"]*inp["motor_rad"])
    applied = inp["alpha_v"]+1j*inp["beta_v"]
    require(peak(applied[1:-1]-command[:-2]) < 1e-10, "incorrect voltage delay")
    for field in CURRENT[:-2]:
        require(inp[field][-1] == inp[field][-2], f"endpoint hold mismatch: {field}")

    kp, ki, k1, k4 = k.F7
    correct = k.REF*OMEGA*(-np.expm1(-data["time_s"]/case.tau_s) if case.tau_s else 1.)
    require(peak(data["reference_rad_s"]-correct) < 1e-11, "request shape")
    error = data["reference_rad_s"]-data["motor_speed_rad_s"]
    require(peak(data["error_rad_s"]-error) < 1e-11, "wrong speed measurement")
    drive = (kp*TORQUE*error/OMEGA + data["integral_nm"]
             - k1*data["est_shaft_nm"] - data["rate_term_nm"])
    require(peak(drive[:-1]-data["torque_request_nm"][:-1]) < 1e-11, "feedback law")
    require(peak(data["torque_request_nm"]-kt*data["iq_request_a"]) < 1e-11, "q map")
    require(peak(data["motor_torque_nm"]-kt*data["iq_a"]) < 1e-11, "motor torque")
    active = (data["iq_request_a"]-data["iq_reference_a"])*error <= 0.
    np.testing.assert_array_equal(data["enabled"][:-1], active[:-1])
    diff = np.diff(data["integral_nm"]) - TORQUE*ki*SPEED_DT/OMEGA*error[:-1]*active[:-1]
    require(peak(diff) < 1e-11, "outer integral")
    if case.mode == "direct":
        np.testing.assert_array_equal(data["est_shaft_nm"], data["shaft_nm"])
        np.testing.assert_array_equal(data["true_rate_term_nm"], data["rate_term_nm"])
        dob = None
    else:
        dob = observer_error(data, case.mode == "drawn")
        require(peak(dob) < 1e-9, "observer timing or input error")
        dob = dob.tolist()

    # Independent mechanical impulse check via quadrature on the current clock.
    momentum = (spec["motor"]["inertia_kg_m2"]*inp["motor_speed_rad_s"]
                + spec["joint"]["load_inertia_kg_m2"]*inp["load_speed_rad_s"])
    m = kt*inp["iq_a"]
    midpoint = (m[:-1]+m[1:])/2
    drift = peak(momentum[1:]-dt*np.cumsum(midpoint-load[:-1]))
    reversed_drift = peak(momentum[1:]-dt*np.cumsum(midpoint+load[:-1]))
    require(drift < .0002 and reversed_drift > 1., "impulse check")
    require(peak(inp["winding_c"]) < THERMAL.stop_winding_c
            and peak(inp["board_c"]) < THERMAL.stop_board_c, "thermal stop")
    tail = data["time_s"] >= DURATION-.2
    load_error = data["load_speed_rad_s"]-data["reference_rad_s"]
    speed_mae, shaft_mae = mae(load_error[tail]), mae((data["est_shaft_nm"]-data["shaft_nm"])[tail])
    current_count = int(inp["current_limited"][:-1].sum())
    voltage_count = int(inp["voltage_limited"][:-1].sum())
    target = k.REF*OMEGA
    iq = k.LOAD*TORQUE/kt
    we = target*spec["motor"]["pole_pairs"]
    nominal_v = math.hypot(we*spec["motor"]["q_inductance_h"]*iq,
                           spec["motor"]["stator_resistance_ohm"]*iq +
                           we*spec["motor"]["flux_linkage_wb"])
    margin_nm, margin_v = kt*case.current_limit_a-k.LOAD*TORQUE, vlim-nominal_v
    if margin_nm < 0:
        require(current_count and speed_mae > 10., "missing overload witness")
        boundary = "torque_shortfall"
    elif margin_v < 0:
        require(voltage_count and speed_mae > 10., "missing voltage witness")
        boundary = "voltage_shortfall"
    elif case.mode == "drawn":
        require(shaft_mae > .6 and speed_mae < 1., "missing observer bias witness")
        boundary = "observer_bias"
    else:
        require(shaft_mae < .02 and speed_mae < 1., "normal tracking outside declared limits")
        boundary = "recovered_after_clipping" if current_count else "nominal"
    return dict(
        boundary=boundary, target_rad_s=target,
        load_speed_final_rad_s=float(data["load_speed_rad_s"][-1]),
        load_speed_mae_rad_s=mae(load_error), last_200ms_load_speed_mae_rad_s=speed_mae,
        last_200ms_shaft_mae_nm=shaft_mae, final_est_shaft_nm=float(data["est_shaft_nm"][-1]),
        requested_current_peak_a=peak(inp["iq_request_a"]),
        clipped_reference_peak_a=peak(iq_ref), measured_iq_peak_a=peak(inp["iq_a"]),
        measured_current_peak_a=peak(np.hypot(inp["id_a"], inp["iq_a"])),
        current_tracking_mae_a=mae(inp["iq_a"][:-1]-iq_ref[:-1]),
        current_limited_ticks=current_count, voltage_limited_ticks=voltage_count,
        speed_integral_frozen_ticks=int((data["enabled"][:-1] == 0).sum()),
        active_current_ticks=n, active_speed_ticks=n//STRIDE,
        peak_voltage_v=peak(mv), nominal_needed_v=nominal_v, reference_margin_nm=margin_nm,
        nominal_voltage_margin_v=margin_v, torque_peak_nm=peak(m),
        shaft_peak_nm=peak(data["shaft_nm"]), winding_peak_c=peak(inp["winding_c"]),
        impulse_residual_nms=drift, opposite_load_residual_nms=reversed_drift,
        observer_rk4_residual_pu_mixed=dob,
    )


def graph(label, case, trace):
    """One graph per case. The perfect-state branch bypasses the sensor-only observer."""
    exact = case.mode == "direct"
    fp = "benchmarks/track_e/swarm/kahsay/closed/kahsay_loop.py:execute"
    kp, ki, k1, k4 = k.F7
    params = [_param("kp", kp, "1"), _param("ki", ki, "1/s"),
              _param("k1", k1, "1"), _param("k4", k4, "s")]
    feedback = ("Exact shaft and rate" if exact else
                ("Fig. 4 numerical route" if case.mode == "drawn" else "Eq. 1 observer route"))
    law = ("m=shaft, d=shaft rate" if exact else
           ("T1*h'=q1*v-m, m'=d+q2*v+c*me" if case.mode == "drawn" else
            "T1*h'=q1*v-m+me, m'=d+q2*v"))
    nodes = [
        _node("clock", None, "Request and load", fp, "r, mL",
              [_param("outer", SPEED_DT, "s"), _param("tau", case.tau_s, "s")], []),
        _node("speed", None, "Normalized speed PI", fp,
              "u=M*(kp*e+I-k1*m-k4*d), freeze if current clip deepens", params, []),
        _node("feedback", None, feedback, fp if exact else "benchmarks/track_e/kahsay.py:observer",
              law if exact else law+", d'=q3*v",
              [] if exact else [_param("p", k.P, "1/s"), _param("a", k.A, "1")], []),
        _node("current", None, "Native dq current PI", "oeal.current_control.current_control_step",
              "radial current and voltage limits, native back-calculation",
              [_param("limit", case.current_limit_a, "A"), _param("Vdc", case.bus_v, "V"),
               _param("tick", CONFIG.control_period_s, "s")], []),
        _node("hold", None, "Stationary voltage hold", "oeal.transforms.inverse_park",
              "inverse Park, delay one current tick", [], []),
        _node("plant", None, "OEAL PMSM and joint", "oeal.multiphysics.coupled_rhs",
              "native dq, thermal and elastic dynamics",
              [_param("T1", k.T1, "s"), _param("T2", case.t2_s, "s"),
               _param("Tc", k.TC, "s"), _param("h", CONFIG.integration_step_s, "s")], []),
    ]
    owners = {
        "clock": ["time_s", "load_nm", "reference_rad_s"],
        "plant": [*PLANT, "motor_torque_nm", "shaft_nm", "true_rate_term_nm"],
        "hold": ["alpha_v", "beta_v"],
        "current": [c for c in CURRENT if c not in ("alpha_v", "beta_v", "iq_request_a")],
        "speed": ["integral_nm", "torque_request_nm", "error_rad_s", "iq_request_a", "enabled"],
        "feedback": ["est_speed_rad_s", "est_shaft_nm", "rate_term_nm"],
    }
    consumers = dict(
        reference_rad_s=["speed"], load_nm=["plant"], motor_rad=["hold"],
        motor_speed_rad_s=["speed", "feedback", "current"], iq_request_a=["current"],
        iq_reference_a=["speed"], current_limited=["speed"], est_shaft_nm=["speed"],
        rate_term_nm=["speed"], id_a=["current"], iq_a=["current"], vd_v=["hold"],
        vq_v=["hold"], alpha_v=["plant"], beta_v=["plant"],
    )
    if exact:
        consumers.update(shaft_nm=["feedback"], true_rate_term_nm=["feedback"])
    else:
        consumers.update(motor_torque_nm=["feedback"])
    nodes_by_column = {col: key for key, cols in owners.items() for col in cols}
    view = evidence._view(dict(binding="kahsay", nodes=nodes, owners=nodes_by_column,
                               targets=consumers, runs={label: dict(trace=trace)}))
    for signal in view["signals"]:
        col = signal["column"]
        if col in CURRENT[:-2] or col in ("torque_request_nm", "enabled"):
            signal["epoch"] = "active hold at tick, previous hold retained at endpoint"
        elif col in CURRENT[-2:] or col == "integral_nm":
            signal["epoch"] = "pre-update memory, final memory at endpoint"
        else:
            signal["epoch"] = "sample at tick including endpoint"
    return view

"""Independent discrete checks against raw two-mass, current and PI columns."""

import math

import numpy as np
from drive import COLUMNS, EVENT, H, N, metadata, require


def peak(x):
    return float(np.max(abs(x)))


def audit(rows, label, law):
    require(rows.shape == (N+1, len(COLUMNS)) and np.all(np.isfinite(rows)), "shape or values")
    a = dict(zip(COLUMNS, rows.T, strict=True))
    desc = metadata(label, law)
    m, g, c = desc["motor"], desc["speed_gains"], desc["control"]
    kt = desc["kt_nm_per_a"]
    target = desc["demand"]["speed_rad_s"]
    require(np.array_equal(a["time_s"], np.arange(N+1)*H)
            and (a["reference_rad_s"] == target).all()
            and np.array_equal(a["load_nm"], kt*(np.arange(N+1) >= EVENT))
            and (a["paper_tl_nm"] == -a["load_nm"]).all()
            and (a["enabled"] == (np.arange(N+1) < N)).all()
            and not a["tripped"].any() and (a["bus_v"] == c["vdc_v"]).all()
            and np.all(rows[0, 1:7] == 0) and np.all(rows[0, 7:10] == 25)
            and all(a[key][0] == 0 for key in (
                "integral_nm", "integral_d_v", "integral_q_v", "held_alpha_v", "held_beta_v")),
            "input, initial state, endpoint or timing mismatch")

    def col(key):
        return a[key][:-1]

    def pair(d, q):
        return np.array([col(d), col(q)])

    errors = {}

    def check(name, err, threshold=2e-9):
        errors[name] = peak(err)
        require(errors[name] <= threshold, f"{name} residual {errors[name]}")

    # Summing the backward-angle update eliminates the measured speed.
    # theta[-1]=0 and z[0]=0. Use this independent positional formula.
    theta, sensed = col("motor_angle_rad"), col("measured_rad_s")
    check("speed_rad_s", a["measured_rad_s"]-np.diff(a["motor_angle_rad"], prepend=0.)/H)
    check("integral_nm", a["integral_nm"][1:] -
          g["ki_nm_per_rad"]*(H*np.arange(1, N+1)*target-theta))
    check("command_nm", col("command_nm")-col("integral_nm")+g["kp_nms_per_rad"]*sensed)
    if g["td_s"]:
        alpha = math.exp(-H/g["td_s"])
        request, command = col("torque_request_nm"), col("command_nm")
        check("td_nm", request - np.r_[0., alpha*request[:-1]+(1-alpha)*command[:-1]])
    else:
        check("ip_nm", col("torque_request_nm")-col("command_nm"))
    check("torque_to_current_a", col("iq_request_a")-col("torque_request_nm")/kt)
    check("electromagnetic_nm", a["electromagnetic_nm"]-kt*a["iq_a"])
    check("shaft_nm", a["shaft_torque_nm"] -
          desc["joint"]["stiffness_nm_per_rad"]*(a["motor_angle_rad"]-a["load_angle_rad"]))

    # Reassemble the inner controller independently as vector operations.
    # The d-axis reference is zero, hence radial current clipping reduces to a scalar clip.
    cap = c["current_limit_a"]
    qref = np.clip(col("iq_request_a"), -cap, cap)
    check("reference_a", qref-col("iq_reference_a"))
    require(np.array_equal(qref != col("iq_request_a"), col("current_limited")),
            "current limiter mask")
    i = pair("id_a", "iq_a")
    error = np.vstack((-i[0], qref-i[1]))
    p = m["pole_pairs"]
    we = p*sensed
    lq, ld = m["q_inductance_h"], m["d_inductance_h"]
    kpi = c["bandwidth_per_s"]*np.array([[ld], [lq]])
    kii = c["bandwidth_per_s"]*m["stator_resistance_ohm"]
    ff = we*np.vstack((-lq*i[1], ld*i[0]+m["flux_linkage_wb"]))
    check("feedforward_v", ff-pair("feedforward_d_v", "feedforward_q_v"))
    z = np.array([a["integral_d_v"], a["integral_q_v"]])
    trial = z[:, :-1]+kii*H*error
    u = kpi*error + trial + ff
    norm = np.hypot(u[0], u[1])
    limit = c["vdc_v"]/math.sqrt(3)
    v = u/np.maximum(1., norm/limit)
    check("command_v", v-pair("vd_v", "vq_v"))
    require(np.array_equal(norm > limit, col("voltage_limited")), "voltage limiter mask")
    check("tracking_v", z[:, 1:]-trial-(1-math.exp(-H*c["tracking_rate_per_s"]))*(v-u))
    electrical = np.exp(1j*p*theta)*(v[0]+1j*v[1])
    check("inverse_park_v", electrical-col("command_alpha_v")-1j*col("command_beta_v"))
    applied = a["held_alpha_v"]+1j*a["held_beta_v"]
    check("delay_v", applied[1:]-electrical)
    check("inverter_v", a["voltage_abs_v"]-np.minimum(abs(applied), limit))
    dq = np.minimum(1., limit/np.maximum(abs(applied), 1e-12))*applied*np.exp(
        -1j*p*a["motor_angle_rad"])
    check("applied_dq_v", dq-a["applied_d_v"]-1j*a["applied_q_v"])
    # All command columns repeat the preceding command at the no-dispatch endpoint.
    for key in ("command_nm", "torque_request_nm", "iq_request_a", "iq_reference_a",
                "current_limited", "feedforward_d_v", "feedforward_q_v", "vd_v", "vq_v",
                "voltage_limited", "command_alpha_v", "command_beta_v"):
        require(a[key][-1] == a[key][-2], "incorrect endpoint command")
    wrong = peak(applied[:-1]-electrical)
    require(wrong > .001, "zero-delay control not separated")

    # Rigid-body angular momentum is insensitive to shaft torque. Trapezoidal
    # integration of measured current is only a tick-grid numerical check.
    momentum = m["inertia_kg_m2"]*a["motor_speed_rad_s"] + (
        desc["joint"]["load_inertia_kg_m2"]*a["load_speed_rad_s"])
    no_load = momentum[1:]-H*np.cumsum(kt*(a["iq_a"][:-1]+a["iq_a"][1:])*.5)
    impulse = H*np.cumsum(col("load_nm"))
    check("tick_trapezoid_nms", no_load+impulse, 2e-4)
    wrong_sign = peak(no_load-impulse)
    require(wrong_sign > .18, "wrong load sign not separated")
    return dict(max_abs=errors, incorrect_same_tick_v=wrong,
                incorrect_paper_tl_as_opposing_nms=wrong_sign)


def settling(y, target):
    bad = np.any(abs(y-target) > .05*target, axis=1)
    indices = np.flatnonzero(bad)
    if not len(indices):
        return 0.
    if indices[-1] == len(bad)-1:
        return None
    return float(H*(indices[-1]+1))


def metrics(rows, label, law):
    a = dict(zip(COLUMNS, rows.T, strict=True))
    m = metadata(label, law)
    motor = m["motor"]
    target = m["demand"]["speed_rad_s"]
    y = rows[:, [4, 6]]
    e = y-target
    # Fixed evaluation rule: final 50 ms including endpoint on both channels.
    tail = peak(e[-round(.05/H)-1:])
    status = "within_5pct_last_50ms" if tail <= .05*target else "tracking_failure"
    iq = m["opposing_nm"]/m["kt_nm_per_a"]
    we = target*motor["pole_pairs"]
    v_required = math.hypot(we*motor["q_inductance_h"]*iq,
                            motor["stator_resistance_ohm"]*iq+we*motor["flux_linkage_wb"])
    return dict(
        status=status, both_initial_return_s=settling(y[:EVENT+1], target),
        both_load_return_s=settling(y[EVENT:], target), last_50ms_max_abs_rad_s=tail,
        load_rms_error_rad_s=float(np.mean(e[EVENT:, 1]**2)**.5),
        full_load_error_integral_rad=float(H*abs(e[:-1, 1]).sum()),
        peak_abs_measured_iq_a=peak(a["iq_a"]), peak_abs_iq_request_a=peak(a["iq_request_a"]),
        peak_abs_outer_integral_nm=peak(a["integral_nm"]),
        peak_abs_reference_a=peak(a["iq_reference_a"][:-1]),
        peak_actual_current_a=peak(np.hypot(a["id_a"], a["iq_a"])),
        peak_voltage_v=peak(a["voltage_abs_v"]), max_winding_c=float(a["winding_c"].max()),
        current_limited_ticks=int(a["current_limited"][:-1].sum()),
        voltage_limited_ticks=int(a["voltage_limited"][:-1].sum()),
        final_motor_rad_s=float(y[-1, 0]), final_load_rad_s=float(y[-1, 1]),
        steady_id0_nominal_required_iq_a=iq, steady_id0_nominal_required_v=v_required,
        steady_id0_nominal_current_margin_a=m["control"]["current_limit_a"]-iq,
        steady_id0_nominal_voltage_margin_v=m["current_pi"]["voltage_limit_v"]-v_required,
    )

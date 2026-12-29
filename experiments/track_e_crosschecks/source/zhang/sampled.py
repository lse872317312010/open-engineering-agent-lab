"""Zhang Fig. 13 sampling sensitivity with the original OEAL torque port."""
import math

import numpy as np
from bounds import CASES, require

from benchmarks.track_e import zhang as paper
from benchmarks.track_e.joint import ideal_joint
from oeal.model_view import _node, _param
from oeal.multiphysics import joint_rhs, joint_terms, rk4
from oeal.studies import DEFAULT, stream

H = DEFAULT["control_period_s"]
DT = DEFAULT["integration_step_s"]
DELAY = DEFAULT["delay_samples"]
N = round(.3/H)
M = round(H/DT)
REFERENCE = 50.
JL = .00013
KS = 2.33
ZETA = .95
COLUMNS = (
    "time_s reference_rad_s motor_angle_rad motor_speed_rad_s load_angle_rad load_speed_rad_s "
    "shaft_nm measured_motor_rad_s measured_load_rad_s integral_nm command_nm requested_nm motor_nm"
).split()
SOURCES = (
    "ports ports joint joint joint joint joint "
    "sensor sensor controller controller actuator actuator"
).split()
CHECK_LIMIT = 1e-7


def parameters(case):
    name, kind = case.split("_")
    jm, ip, ipf = paper.RIG[name]
    table7 = ipf if kind == "ipf" else ip
    require(CASES[case][:2] == (round(jm*1e6), round(table7*1e3)) and DELAY == 1
            and (H, DT, M, N) == (50e-6, 5e-6, 10, 6000), "input or clock drift")
    g = paper.design(JL/jm, ZETA, math.sqrt(KS/JL), jm, kind == "ipf")
    return jm, table7, g


def choices(readings):
    candidates = readings["candidate_sets"]["1"]["fig14"]
    for case in CASES:
        yield case+"_direct", (case, "direct", 0., 0)
        yield case+"_diff", (case, "diff", 0., 0)
        yield case+"_delayed", (case, "diff", 0., DELAY)
        for i, data in candidates.items():
            yield case+"_q"+i, (case, "ticks", data["midpoint_rad_s"], 0)


def native(case, mode, quantum, delay, count=N, substeps=M):
    """Only the sampler/controller is new. Torque is held throughout each plant block."""
    require(mode in ("direct", "diff", "ticks") and delay in (0, 1)
            and ((mode == "ticks" and math.isfinite(quantum) and quantum > 0)
                 or (mode != "ticks" and quantum == 0))
            and 0 < count <= N and substeps >= 1, "invalid sampling hypothesis")
    jm, _, g = parameters(case)
    motor, joint = ideal_joint(jm, JL, KS)
    kp, ki, td = g["kp_nms_per_rad"], g["ki_nm_per_rad"], g["td_s"]
    smooth = -math.expm1(-H/td) if td else 0.
    z, filtered, pending, prev_m, prev_l = 0., 0., 0., 0., 0.
    x = np.zeros(4)
    rows = np.empty((count+1, len(COLUMNS)))
    dt = H/substeps

    def rhs(_t, state):
        return joint_rhs(state, motor, joint, held, 0.)

    for k in range(count+1):
        tm, wm, tl, wl = x
        if mode == "direct":
            seen_m, seen_l = wm, wl
        elif mode == "ticks":
            cm = math.floor(tm/(H*quantum)+.5)
            cl = math.floor(tl/(H*quantum)+.5)
            seen_m, seen_l = (cm-prev_m)*quantum, (cl-prev_l)*quantum
            prev_m, prev_l = cm, cl
        else:
            seen_m, seen_l = (tm-prev_m)/H, (tl-prev_l)/H
            prev_m, prev_l = tm, tl
        command = z-kp*seen_m
        requested = filtered if td else command
        held = pending if delay else requested
        rows[k] = (k*H, REFERENCE, *x, joint_terms(x, joint)[3], seen_m, seen_l,
                   z, command, requested, held)
        if k != count:
            z += H*ki*(REFERENCE-seen_m)
            filtered += smooth*(command-filtered)
            pending = requested
            for j in range(substeps):
                x = rk4(rhs, k*H+j*dt, x, dt)
    return rows


def analytic(case, mode, quantum, delay, count=N):
    """Independent closed-form check at ticks, not a replacement plant.

    Inertia-weighted motion is ballistic. Under a constant motor torque, the
    relative angle oscillates around a constant offset. Use one trigonometric
    identity per tick and re-compute the entire digital feedback history.
    """
    micro, _, _, _ = CASES[case]
    jm, jl, ks = micro*1e-6, 130e-6, 2.33
    total = jm+jl
    r = jl/jm
    omega = math.sqrt(ks/jl)
    freq = math.sqrt(ks*(1/jm+1/jl))
    c, s = math.cos(freq*H), math.sin(freq*H)
    a = 19/20
    ipf = case.endswith("_ipf")
    if ipf:
        d = math.sqrt(1+r)-1
        b = d*(a+1)/(2*a-d)
        factor = 1+2*(a+b)
        kp = (1+r)**.75*jm*omega
        ki = jm*omega*omega*(1+r)/factor
        memory = math.exp(-omega*(1+r)**.25*factor*H)
    else:
        kp, ki = jm*omega*(2*a+r/(2*a)), ks/r
    cm = cv = twist = spin = integrated = applied = history = 0.
    prev = (0., 0.)
    raw = np.empty((count+1, len(COLUMNS)))
    for k in range(count+1):
        tm, tl = cm+twist*jl/total, cm-twist*jm/total
        wm, wl = cv+spin*jl/total, cv-spin*jm/total
        if mode == "ticks":
            ticks = [math.floor(v/H/quantum+.5) for v in (tm, tl)]
            feedback, load = [(v-o)*quantum for v, o in zip(ticks, prev, strict=True)]
            prev = ticks
        elif mode == "diff":
            feedback, load = (tm-prev[0])/H, (tl-prev[1])/H
            prev = (tm, tl)
        else:
            feedback, load = wm, wl
        u = integrated*ki-kp*feedback
        desired = applied if ipf else u
        force = history if delay else desired
        raw[k] = [k*H, 50., tm, wm, tl, wl, ks*twist, feedback, load,
                  integrated*ki, u, desired, force]
        if k == count:
            break
        integrated += H*(50.-feedback)
        if ipf:
            applied = applied*memory + (1-memory)*u
        history = desired
        cm += H*cv + H**2*force/(2*total)
        cv += H*force/total
        axis = force/(freq**2*jm)
        twist, spin = (axis+(twist-axis)*c + spin*s/freq,
                       spin*c - freq*(twist-axis)*s)
    return raw


def last_return(y):
    out = np.abs(y-REFERENCE) > .05*REFERENCE
    indices = np.flatnonzero(np.any(out, axis=1))
    require(len(indices) and indices[-1] != len(y)-1, "no return before 0.3 s")
    return int(indices[-1])+1


def metrics(rows, case, mode, quantum, delay):
    jm, reported, _ = parameters(case)
    require(rows.shape == (N+1, len(COLUMNS))
            and np.array_equal(rows[:, 0], np.arange(N+1)*H)
            and (rows[:, 1] == 50).all() and (rows[0, 2:] == 0).all()
            and np.isfinite(rows).all(), "unexpected stream, input or initial state")
    check = analytic(case, mode, quantum, delay)
    errors = np.max(np.abs(rows-check), axis=0)
    require(errors.max() <= CHECK_LIMIT, f"closed-form tick mismatch {case}/{mode} {errors}")
    mom = jm*rows[:, 3]+JL*rows[:, 5]
    energy = (jm*rows[:, 3]**2 + JL*rows[:, 5]**2 + rows[:, 6]**2/KS)*.5
    balance = np.diff(energy) - rows[:-1, 12]*np.diff(rows[:, 2])
    momentum = np.diff(mom)-H*rows[:-1, 12]
    require(np.max(abs(balance)) < 1e-12 and np.max(abs(momentum)) < 1e-14,
            "energy or momentum mismatch")
    outputs = {}
    for name, idx in (("physical", [3, 5]), ("sensed", [7, 8])):
        y = rows[:, idx]
        settle = [last_return(y[:, ids]) for ids in ([0], [1], [0, 1])]
        outputs[name] = dict(settling_ticks=settle,
                             settling_ms=[v*H*1e3 for v in settle],
                             table7_minus_both_ms=(reported-settle[-1]*H)*1e3,
                             peaks_rad_s=np.max(y, axis=0).tolist(),
                             peak_time_s=(H*np.argmax(y, axis=0)).tolist(),
                             final_60ms_range_rad_s=np.ptp(y[-1201:], axis=0).tolist())
    if quantum:
        counts = rows[:, [2, 4]]/(quantum*H)
        margin = float(np.min(abs(counts-np.floor(counts)-.5)))
        require(margin > max(errors[2], errors[4])/(quantum*H)
                and np.array_equal(rows[:, [7, 8]], check[:, [7, 8]]), "tick boundary")
        outputs["minimum_count_boundary_gap_counts"] = margin
    return dict(max_abs_oracle_error_by_column=dict(zip(COLUMNS, errors.tolist(), strict=True)),
                max_abs_work_defect_j=float(np.max(abs(balance))),
                max_abs_angular_impulse_defect_nms=float(np.max(abs(momentum))),
                table7_reference_ms=round(reported*1000), **outputs)


def make_run(case, mode, quantum, delay, rows=None):
    jm, _, g = parameters(case)
    if rows is None:
        rows = native(case, mode, quantum, delay)
    return dict(case=case, sensor=mode, quantum_rad_s=quantum, extra_delay_ticks=delay,
                jm_kg_m2=jm, jl_kg_m2=JL, ks_nm_per_rad=KS, gains=g,
                metrics=metrics(rows, case, mode, quantum, delay),
                trace=stream(COLUMNS, rows, "control_ticks_and_endpoint"))


def graph():
    nodes = [
        _node("ports", None, "§6 reference", paper.DOI, "50 rad/s to 0.3 s⁻", [], []),
        _node("joint", None, "Native lossless joint", "oeal.multiphysics.joint_rhs",
              "Ts=Ks(θm−θL), load_nm=0", [_param("Ks", KS, "N m/rad")], []),
        _node("sensor", None, "Speed readings", paper.DOI+" Fig. 13 and hypotheses",
              "direct, Δθ/h, or Δcount × quantum", [_param("h", H, "s")], []),
        _node("controller", None, "Sampled IP", paper.DOI+" Fig. 2, §6",
              "z[k+1]=z[k]+h KI(r−ym), u[k]=z[k]−KP ym", [], []),
        _node("actuator", None, "Ideal torque, optional digital lag", paper.DOI+" Fig. 13",
              "f[k+1]=u[k]+(f[k]−u[k]) exp(−h/Td), request u or f", [], []),
    ]
    targets = dict(reference_rad_s=["controller"], measured_motor_rad_s=["controller"],
                   command_nm=["actuator"], motor_nm=["joint"])
    return dict(nodes=nodes, owners=dict(zip(COLUMNS, SOURCES, strict=True)), targets=targets)


def wiring(mode):
    data = graph()["targets"]
    inputs = (["motor_speed_rad_s", "load_speed_rad_s"] if mode == "direct"
              else ["motor_angle_rad", "load_angle_rad"])
    return data | {name: ["sensor"] for name in inputs}

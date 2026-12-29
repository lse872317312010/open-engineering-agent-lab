"""Conditional continuous one-pole reference at the existing Track E joint and PI ports."""

import math

import numpy as np
from benchmarks.track_e import kahsay as k
from benchmarks.track_e.joint import ideal_joint
from oeal.model_view import _node, _param
from oeal.multiphysics import joint_rhs, joint_terms, rk4
from oeal.studies import stream

from consistency import GAINS, MODES, TABLES
from readback import edges, signed
from transfer import COMPARATORS, direct_gains, oracle


def reference(t, tau):
    if tau < 0:
        raise ValueError("invalid reference time")
    return -k.REF*math.expm1(-t/tau) if tau else k.REF


def integrate(t2, gains, mode, tau, *, subdivisions=1):
    """Same state order as the baseline k._native. Evaluate r(t) at every RK stage."""
    p, drawn = MODES[mode]
    motor, joint = ideal_joint(k.T1, t2, 1/k.TC)
    kp, ki, k1, k4 = gains
    x = np.zeros(5 if p is None else 8)
    rows = np.empty((k.LAST+1, len(k.COLUMNS)+(0 if p is None else len(k.EST))))

    def outputs(t, state):
        _, _, rate, shaft = joint_terms(state[:4], joint)
        m, d = state[6:] if p else (shaft, rate * joint.stiffness_nm_per_rad)
        error = reference(t, tau) - state[1]
        return shaft, kp*error+state[4]-k1*m-k4*d, k4*d, error

    def rhs(t, state):
        _, drive, _, error = outputs(t, state)
        motion = joint_rhs(state[:4], motor, joint, drive, load)
        extra = ()
        if p == k.P:
            extra = k.observer(state[1], drive, state[5:], printed=drawn)
        elif p is not None:
            # Ref. 63 pulsations with companion a=1. Same Eq. 1 interpretation.
            h, m, d = state[5:]
            v = state[1]-h
            extra = ((drive-m)/k.T1+3*p*v, d-3*k.T1*p**2*v, -k.T1*p**3*v)
        return np.array([*motion, ki*error, *extra])

    h = k.DT/subdivisions
    for i in range(k.LAST+1):
        t = i*k.DT
        load = k.LOAD if i >= k.EVENT else 0.
        shaft, drive, term, _ = outputs(t, x)
        rows[i] = [t, reference(t, tau), load, x[0], x[2], x[1], x[3], shaft,
                   drive, x[4], term, *x[5:7]]
        if i < k.LAST:
            # Load is the interval value at all four stages, before and after the edge.
            for j in range(subdivisions):
                x = rk4(rhs, t+j*h, x, h)
    return rows


def run_set(t2):
    for zeta, omega in COMPARATORS:
        yield f"df_z{int(zeta*10):02}_w{int(omega)}", direct_gains(t2, zeta, omega), "state"
    for name, gains in GAINS.items():
        for mode in MODES if name == "f7" else ("state", "p90"):
            yield name+"_"+mode, gains, mode


def nodes(tau):
    return [
        _node("schedule", None, "Conditional one-pole speed and opposing load", "Fig. 9b area",
              "r(t) = 0.5 (1-exp(-t/tau)), opposing load from 1.5 s",
              [_param("tau", tau, "s"), _param("h", k.DT, "s")], []),
        _node("joint", None, "Normalized lossless joint", "Eq. 1 + oeal.multiphysics.joint_rhs",
              "Unit reporting bases. Ideal torque", [_param("Tc", k.TC, "s")], []),
        _node("pi", None, "PI with two feedbacks", "Fig. 3, Eqs. 2-5 or Table 5",
              "me = kp (r - w1) + I - k1 m - k4 d", [], []),
        _node("dob", None, "Observer variants", "Eqs. 6-8 with Eq. 1 or Fig. 4 wiring",
              "drawn90 injects me at m', remaining observer modes at T1 h'", [], []),
    ]


def study(images, tau):
    runs, pairs, direct_speeds = {}, {}, []
    for j, t2 in enumerate(k.T2_CASES):
        values = {}
        for label, gains, mode in run_set(t2):
            name = f"{label}_{j+1}x"
            p, drawn = MODES[mode]
            raw = integrate(t2, gains, mode, tau)
            y = raw[:, 5:9]
            values[label] = y
            target = oracle(t2, gains, p, tau, printed=drawn)
            error = np.max(np.abs(y-target), axis=0)
            if not np.isfinite(raw).all() or not np.all(error < 1e-5):
                raise ValueError(f"rational oracle mismatch {name}: {error}")
            cols = k.COLUMNS + (k.EST if p else [])
            ownership = k.OWNERS | {"rate_term_nm": "dob"} if p else {c: k.OWNERS[c] for c in cols}
            run = dict(
                trace=stream(cols, raw, "solver_samples"), owners=ownership,
                targets=k.DOB if p else k.DIRECT, mode=mode, t2_s=t2, p_per_s=p,
                gains=list(gains), oracle_max_abs_pu=error.tolist(),
            )
            if label.startswith("df") or label.startswith("f7"):
                branch = "direct" if label.startswith("df") else "optimized"
                run["checks"] = edges(images, branch, j, y)
            # Explicit finite-storage residual in the empirical integral identity.
            time = raw[:k.EVENT+1, 0]
            load_area = np.trapezoid(1-raw[:k.EVENT+1, 6]/k.REF, time)
            command_area = tau * -math.expm1(-k.EVENT*k.DT/tau)
            storage = (raw[k.EVENT, 9]/gains[1] + k.TC*raw[k.EVENT, 7])/k.REF
            run["area"] = dict(output_s=float(load_area), input_s=command_area,
                               storage_s=float(storage),
                               trapezoid_residual_s=float(load_area-command_area-storage))
            runs[name] = run
        base = values["df_z07_w30"]
        direct_speeds.append(base[:k.EVENT, 1])
        for label, y in values.items():
            if label.startswith("df"):
                continue
            delta = base-y
            published = np.array(TABLES[label[:2]][j])
            measured = np.abs(delta).mean(axis=0)
            pair = dict(published_pu=published.tolist(), conditional_mae_pu=measured.tolist(),
                        delta_pu=(measured-published).tolist())
            if label.startswith("f7"):
                pair["signed_panels"] = signed(images, j, delta)
            pairs[f"{label}_{j+1}x"] = pair
    spread = np.max(np.ptp(direct_speeds, axis=0))
    if spread > 1e-10:
        raise ValueError("unexpected inertia dependence in pre-load direct load speed")
    return runs, dict(eq25=pairs, df_z07_w30_startup_load_speed_spread_pu=float(spread))

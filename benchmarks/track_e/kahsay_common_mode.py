"""Conditional OEAL mechanical observer check; not paper reproduction."""
import hashlib
import json
import math
from pathlib import Path

import numpy as np

from benchmarks.track_e import kahsay
from benchmarks.track_e.joint import ideal_joint
from oeal.multiphysics import joint_rhs, joint_terms, rk4

T1, TC, DT = .203, .0026, .0005
TS = (.285, .570, .855)
POLES = ((1., 90.), (.7, 100.))
COLS = ("time_s", "motor_torque_nm", "load_torque_nm", "motor_speed_rad_s",
        "load_speed_rad_s", "shaft_torque_nm", "shaft_rate_nm_s",
        "conditional_m_nm", "conditional_d_nm_s", "literal_m_numeric",
        "literal_d_numeric", "reduced_v_rad_s", "reduced_m_nm", "reduced_d_nm_s")


def run(t2, a, p, *, pair=False, inertia_scale=1.):
    """Same differential excitation; pair=True adds only common acceleration."""
    motor, joint = ideal_joint(T1, t2, 1/TC)
    model_t1 = T1*inertia_scale
    q1 = model_t1*(2*a+1)*p
    q2 = -model_t1*(2*a+1)*p*p
    q3 = -model_t1*p**3

    def inputs(t):
        u = .18*math.sin(2*math.pi*3*t) + .20*(1-math.cos(2*math.pi*2*t))
        load = .12*math.sin(2*math.pi*5*t)
        common = .25*math.sin(2*math.pi*4*t) + .10*(1-math.cos(2*math.pi*2*t))
        return (u+common, load-(t2/T1)*common) if pair else (u, load)

    def rhs(t, x):
        u, load = inputs(t)
        shaft = joint_terms(x[:4], joint)[3]
        h, m, d, h_l, m_l, d_l, v, m_r, d_r = x[4:]
        e, e_l = x[1]-h, x[1]-h_l
        # Use the exact existing E observer for its original setting.
        if (a, p, inertia_scale) == (1., 90., 1.):
            obs = kahsay.observer(x[1], u, (h, m, d))
            literal = kahsay.observer(x[1], u, (h_l, m_l, d_l), printed=True)
        else:
            obs = ((u-m+q1*e)/model_t1, d+q2*e, q3*e)
            literal = ((-m_l+q1*e_l)/model_t1, d_l+q2*e_l+u, q3*e_l)
        # Reduced error coordinates independently differentiate w1-h.
        mismatch = (u-shaft)*(1/T1-1/model_t1)
        return np.r_[joint_rhs(x[:4], motor, joint, u, load),
                     obs, literal,
                     (m_r-shaft-q1*v)/model_t1+mismatch, d_r+q2*v, q3*v]

    x = np.zeros(13)
    rows = []
    for i in range(1001):
        t = i*DT
        u, load = inputs(t)
        _, _, rate, shaft = joint_terms(x[:4], joint)
        rows.append([t, u, load, x[1], x[3], shaft, rate/TC, *x[5:7],
                     *x[8:10], *x[10:]])
        if i < 1000:
            x = rk4(rhs, t, x, DT)
    return np.array(rows)


def compare(first, second):
    def max_gap(col):
        return float(np.max(np.abs(first[:, col]-second[:, col])))

    return {
        "shaft_max_gap_nm": max_gap(5),
        "shaft_rate_max_gap_nm_s": max_gap(6),
        "motor_torque_max_gap_nm": max_gap(1),
        "common_speed_max_gap_rad_s": max_gap(3),
        "corrected_m_max_gap_nm": max_gap(7),
        "corrected_d_max_gap_nm_s": max_gap(8),
        "literal_m_numeric_max_gap": max_gap(9),
        "literal_d_numeric_max_gap": max_gap(10),
        "reduced_oracle_max_abs_error": float(max(
            np.max(np.abs(r[:, 7:9]-r[:, 12:14])) for r in (first, second))),
        "actual_corrected_m_max_error_nm": float(np.max(np.abs(first[:, 7]-first[:, 5]))),
    }


def probe(output):
    output.mkdir(parents=True, exist_ok=False)
    cases = {}
    for t2 in TS:
        for a, p in POLES:
            name = f"t2-{t2:.3f}-a-{a:.1f}-p-{int(p)}"
            first, second = (run(t2, a, p, pair=flag) for flag in (False, True))
            result = compare(first, second)
            for flag, trace in (("base", first), ("paired", second)):
                path = output / f"{name}-{flag}.csv"
                np.savetxt(path, trace, delimiter=",", header=",".join(COLS), comments="")
                result[flag+"_sha256"] = hashlib.sha256(path.read_bytes()).hexdigest()
            cases[name] = result
    first, second = (run(TS[0], *POLES[0], pair=flag, inertia_scale=1.05)
                     for flag in (False, True))
    negative = compare(first, second)
    for flag, trace in (("base", first), ("paired", second)):
        path = output / f"inertia-mismatch-{flag}.csv"
        np.savetxt(path, trace, delimiter=",", header=",".join(COLS), comments="")
        negative[flag+"_sha256"] = hashlib.sha256(path.read_bytes()).hexdigest()
    result = dict(cases=cases, inertia_mismatch_negative=negative,
                  status="simulated_bounded_component", evidence_level="model_simulated",
                  scientific_acceptance="not_evaluated",
                  closed_loop_admission="blocked_experimental_binding_only",
                  source="https://www.mdpi.com/1996-1073/18/8/1914",
                  reference_63="https://www.mdpi.com/1996-1073/17/19/4786",
                  dt=DT, duration=.5, test="synthetic paired common-mode excitation")
    (output/"summary.json").write_text(json.dumps(result, indent=2, allow_nan=False)+"\n")
    return result


if __name__ == "__main__":
    import sys

    print(json.dumps(probe(Path(sys.argv[1])), indent=2))

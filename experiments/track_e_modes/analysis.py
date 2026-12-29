"""Bind the two representations of each old intervention and the six new probes."""
import math

import numpy as np

from experiments.track_e_joint import drive as d
from experiments.track_e_joint import metrics, reference
from experiments.track_e_joint.drive import JL, JM, KT, STRIDE, H, K, N, require

from . import linear, wang

HIST = ("ipf", "ip", "pi", "position_pi", "cta", "modified", "wpi", "w29", "w29_alt", "dob")
NONLINEAR = ("cta", "modified")
PAPERS = {
    "zhang": ("ipf", "pi_ipf", "ip", "pi"),
    "liu": ("modified", "cta", "position_pi"),
    "wang": ("w29", "w_sign", "w29_alt", "eso_alt", "pi_alt", "w_sense", "wpi"),
    "kahsay": ("dob", "pi_dob", "pi"),
}
RANK = dict(ipf=5, ip=4, pi=4, dob=7, position_pi=5, cta=2, modified=2,
            wpi=4, w29=7, w29_alt=7)


def sampled_cycle(y):
    """Equation 8 observer with the actual measured input, not the clamped case."""
    e = y[:, 17]-y[:, 7]
    r = y[:, 18]
    signed = np.sign(e[:-1])
    force = H*y[:-1, 11]/JM-np.diff(y[:, 7])
    step = H*(r[:-1]-100*signed*np.sqrt(abs(e[:-1]))-30*e[:-1])
    check = reference.check
    change = e[1:]*e[:-1] < 0
    streak = longest = 0
    for crossing in change:
        streak = streak+1 if crossing else 0
        longest = max(streak, longest)
    return dict(transitions=len(change), crossings=int(change.sum()), longest=longest,
                last_49_crossings=int(change[-49:].sum()), rms_e_rad_s=metrics.rms(e[:-1]),
                forcing_rad_s=metrics.rms(force),
                h_defect_rad_s=check(np.diff(e), step+force, "forced h"),
                r_defect_rad_s2=check(np.diff(r), -H*(300*signed+50*e[:-1]), "forced r"))


def ringdown(delta, rank):
    """Fit twist alone for 300 ms. Report velocity holdout even if it fails."""
    q, wm, wl = delta.T
    h = np.lib.stride_tricks.sliding_window_view(q[:300], 100).T
    u, s, v = np.linalg.svd(h[:, :-1], full_matrices=False)
    block = u[:, :rank].T@h[:, 1:]@v[:rank].T/s[:rank]
    roots = np.linalg.eigvals(block).astype(complex)
    lam = np.log(roots)/H
    basis = roots[None, :]**np.arange(400)[:, None]
    coeff = np.linalg.lstsq(basis[:300], q[:300], rcond=None)[0]
    score = abs(coeff)*np.linalg.norm(basis[:300], axis=0)
    select = np.flatnonzero((lam.imag > 2.5*math.tau) & (lam.imag < 100*math.tau))
    require(len(select), "no torsional candidate")
    i = select[score[select].argmax()]
    z = lam[i]
    ratio = 1+JL*z*z/K

    def relative(prediction, signal):
        return float(np.linalg.norm((prediction.real-signal)[300:])/np.linalg.norm(signal[300:]))

    # JL * derivative(wl) = K q after removal, wm = wl + derivative(q).
    predicted = basis@(K*coeff/(JL*lam))
    return dict(rank=rank, hz=float(z.imag/math.tau), exponent_per_s=float(z.real),
                motor_to_load_ratio=float(abs(ratio)), twist_holdout=relative(basis@coeff, q),
                output_holdout=relative(predicted, wl),
                motor_holdout=relative(predicted+basis@(lam*coeff), wm))


def observe(key, x, off, y=None, cfg=None):
    """off starts at load onset. Historical series continue through removal."""
    law, gains = (key, None) if cfg is None else (cfg["law"], cfg["gains"])
    s = d.ON*STRIDE
    selected = x[s:s+len(off)]
    require(np.array_equal(selected[:, 0], off[:, 0]) and not off[:, 11].any(),
            "counterfactual clock or load")
    require(not x[:, -2:].any() and not off[:, -2:].any(), "clipped nominal signal")
    delta = selected-off
    data = np.column_stack((delta[:, 3]-N*delta[:, 5], delta[:, 4], N*delta[:, 6]))
    out = dict(current_headroom_a=float(15-max(abs(x[:, 13]))),
               voltage_headroom_v=float(48/math.sqrt(3)-max(np.hypot(x[:, 15], x[:, 16]))),
               source="archived" if cfg is None else "probe", linear=None)
    over = np.flatnonzero(abs(x[:, 13]) > d.CASES["limited"].amps)
    out["first_over_075_tick"] = int(over[0]) if len(over) else None
    out["current_required_a"] = float(max(abs(x[:, 13])))
    out["voltage_required_v"] = float(max(np.hypot(x[:, 15], x[:, 16])))
    actual = data[::STRIDE]
    prediction = None
    if law not in NONLINEAR:
        out["linear"] = linear.describe(law, gains)
        prediction = linear.predict(linear.model(law, gains), len(actual))
        out["pulse_peak_defects"] = np.max(abs(actual-prediction), axis=0).tolist()
    if cfg is None:
        out["measured_mode"] = ringdown(data[-8000:].reshape(400, 20, 3).mean(axis=1), RANK[key])
    if key == "modified":
        out["driven_observer"] = sampled_cycle(y)
    if key in ("w29", "w29_alt"):
        out["observer"] = wang.evaluate(x, y)
    # Values for the standalone HTML are the capture rows, without smoothing.
    series = dict(t=x[::STRIDE, 0].tolist(), motor=x[::STRIDE, 4].tolist(),
                  output=(N*x[::STRIDE, 6]).tolist(),
                  twist=(x[::STRIDE, 3]-N*x[::STRIDE, 5]).tolist(),
                  command=(KT*x[1::STRIDE, 13]).tolist(),
                  delta=actual[:, 2].tolist(), delta_twist=actual[:, 0].tolist(),
                  predicted=None if prediction is None else prediction[:, 2].tolist())
    if out["linear"] and out["linear"]["stable"]:
        f = np.geomspace(.1, 40, 301)
        response = linear.response(linear.model(law, gains), f, derivative=True)
        series.update(hz=f.tolist(), mag_m=abs(response[:, 1]).tolist(),
                      mag_l=abs(response[:, 2]).tolist())
    return out, series


def constraints():
    """Known continuous ideal coordinates. Never infer unreported settings."""
    g = d.zhang.design(.75, .95, 1., 1., True)
    rows = []
    for zeta, (_, _, td, ki, kp) in d.zhang.TABLE3.items():
        rows.append(dict(zeta=zeta, printed_kp=kp, hurwitz_gap=kp-td*ki))
    k = d.kahsay
    kp, ki, k1, k4 = k.F7
    # Perfect full-state feedback only. The third quartic Hurwitz determinant
    # is T2*(kp*k4*T1 + T2*(kp*TC+k4)*(kp*(1+k1)-ki*k4)).
    limit = -kp*k4*k.T1/((kp*k.TC+k4)*(kp*(1+k1)-ki*k4))
    return dict(shaft_free_hz=math.sqrt(K*(1/JM+1/JL))/math.tau,
                motor_locked_hz=math.sqrt(K/JL)/math.tau,
                zhang=dict(design_kp=g["kp_nms_per_rad"], table3=rows),
                kahsay=dict(ideal_state_t2_strict_lower_s=limit, t2_cases=list(k.T2_CASES)),
                wang_sign=linear.sign_boundary(), wang_balanced=wang.harmonics())


def ideal_dob():
    """Continuous ideal speed coordinates, not a limit on the sampled controller."""
    from scipy.optimize import brentq

    k = d.kahsay
    kp, ki, k1, k4 = k.F7

    def poles(t2, a, p):
        def col(x):
            motor, load, shaft, integral, h, m, rate = x
            torque = integral-kp*motor-k1*m-k4*rate
            innovation = motor-h
            return [(torque-shaft)/k.T1, shaft/t2, (motor-load)/k.TC, -ki*motor,
                    (torque-m)/k.T1+(2*a+1)*p*innovation,
                    rate-k.T1*(2*a+1)*p**2*innovation, -k.T1*p**3*innovation]
        return np.linalg.eigvals(np.array([col(x) for x in np.eye(7)]).T)

    edges = []
    for t2 in k.T2_CASES:
        def axis(p, t2=t2):
            return float(max(poles(t2, 0., p).real))
        lo, hi = 10., 50.
        require(axis(lo) > 0 > axis(hi), "unknown observer boundary")
        edges.append(dict(t2_s=t2, zero_a_crossing_per_s=brentq(axis, lo, hi)))
    signs = []
    for a in (.02042, .02043):
        values = poles(.855, a, 15.)
        signs.append(dict(a=a, right_half=int(sum(values.real > 0)),
                          max_real_per_s=float(max(values.real))))
    require([s["right_half"] for s in signs] == [2, 0], "f7 counterexample")
    return dict(edges=edges, synthetic_point=dict(t2_s=.855, p_per_s=15., witnesses=signs))

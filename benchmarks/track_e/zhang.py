"""Zhang et al. Continuous IP/IPF witnesses on the original mechanical joint."""

import math
from fractions import Fraction

import numpy as np

from benchmarks.track_e.joint import ideal_joint
from oeal.model_view import _node, _param
from oeal.multiphysics import joint_rhs, joint_terms, rk4
from oeal.studies import stream

DOI = "10.3390/machines13070573"
URL = "https://www.mdpi.com/2075-1702/13/7/573"
TABLE3 = {  # zeta1 -> zeta2, radius, Td, KI/Jm, KP/Jm
    .75: (.480, 1.150, .251, .506, .521),
    .85: (.434, 1.150, .244, .491, .521),
    .95: (.399, 1.150, .235, .473, .521),
}
# Table 6 and Table 7 (IP and IPF reference times).
RIG = {"100": (.000130, .150, .057), "073": (.000178, .155, .062),
       "056": (.000232, .160, .063)}
COLUMNS = (
    "time_s reference_rad_s paper_tl_nm load_nm motor_angle_rad motor_speed_rad_s "
    "load_angle_rad load_speed_rad_s shaft_nm integral_nm command_nm motor_nm "
    "expm_motor_rad_s expm_load_rad_s"
).split()
STATE_KEYS = COLUMNS[4:12]
TOL = 2e-6


def design(r, a, wa, jm, ipf):
    """Eqs. 13–16 or 28–36, with zeta1 >= zeta2 for IPF."""
    if not all(math.isfinite(v) and v > 0 for v in (r, a, wa, jm)) or a > 1:
        raise ValueError("invalid design parameters")
    if ipf:
        root = math.sqrt(1+r)
        if r > 16/9 or a < (root+math.sqrt(r)-1)/2:
            raise ValueError("outside Eqs. 35–36")
        b = (root+1)/(2-(root-1)/a)-1
        w = wa*math.sqrt(root)
        g = 1+2*(a+b)
        td, ki, kp = 1/(w*g), jm*w**4/(wa**2*g), jm*w**3/wa**2
    else:
        b = r/(4*a)
        if b > 1:
            raise ValueError("IP damping ratio out of range")
        w, td, ki, kp = wa, 0., jm*wa**2, 2*jm*wa*(a+b)
    return dict(zeta1=a, zeta2=b, radius_rad_s=w, td_s=td, ki_nm_per_rad=ki, kp_nms_per_rad=kp)


def _oracle(jm, jl, ks, kp, ki, td, dt):
    """Independent checks in (wm, wl, Ts, z, thetaL, [Tm]) coordinates."""
    from scipy.linalg import expm

    n = 6 if td else 5
    aug = np.zeros((n+2, n+2))
    aug[0, 2], aug[1, 2], aug[1, n+1] = -1/jm, 1/jl, 1/jl
    aug[2, :2] = ks, -ks
    aug[3, 0], aug[3, n], aug[4, 1] = -ki, ki, 1.
    if td:
        aug[0, 5] = 1/jm
        aug[5, [0, 3, 5]] = -kp/td, 1/td, -1/td
    else:
        aug[0, [0, 3]] = -kp/jm, 1/jm
    # Independently compare the resolvent with Eqs. 4–6 and 17–19.
    a2, n2 = ks/jl, ks/jl+ks/jm
    errors = []
    for p in (.2, .4+.8j, 1j, .3+2.1j):
        s = p*math.sqrt(a2)
        den = jm*s**2*(td*s+1)*(s**2+n2) + (kp*s+ki)*(s**2+a2)
        expected = np.array([ki*(s**2+a2), ki*a2,
                             s/jl*((td*s+1)*(jm*s**2+ks)+kp*s+ki)])/den
        h = np.linalg.solve(s*np.eye(n)-aug[:n, :n], aug[:n, n:])
        actual = h[[0, 1, 1], [0, 0, 1]]
        errors.append(float(np.max(abs(expected-actual)/(1+abs(expected)))))
    if not max(errors) < 1e-10:
        raise ValueError("transfer mismatch")
    return expm(aug*dt), max(errors)


def _design_error(r, a, b, w, wa, kp, ki, td, jm):
    """Coefficients in s/wa, avoiding high powers of the rig frequency."""
    q = w/wa
    target = np.convolve([1., 2*a*q, q*q], [1., 2*b*q, q*q])
    if td:
        target = np.convolve([1., q], target)*td*wa
    p, i, t = kp/(jm*wa), ki/(jm*wa**2), td*wa
    actual = [t, 1., t*(1+r)+p, 1+r+i, p, i]
    return float(np.max(abs(target-actual[-len(target):])))


def _case(jm, jl, ks, a, ipf, *, rig=False, printed=False, disturbance=False):
    motor, joint = ideal_joint(jm, jl, ks)
    r, wa = jl/jm, math.sqrt(ks/jl)
    g = design(r, a, wa, jm, ipf)
    if printed:
        if not (ipf and r == .75 and wa == 1 and jm == 1):
            raise ValueError("Table 3 only applies to its normalized case")
        b, w, td, ki, kp = TABLE3[a]
        g.update(zeta2=b, radius_rad_s=w, td_s=td, ki_nm_per_rad=ki, kp_nms_per_rad=kp)
    kp, ki, td = g["kp_nms_per_rad"], g["ki_nm_per_rad"], g["td_s"]
    defect = _design_error(r, a, g["zeta2"], g["radius_rad_s"], wa, kp, ki, td, jm)
    if not (defect > .9 if printed else defect < 1e-10):
        raise ValueError("unexpected pole assignment residual")
    ref, dt = (50., .0001) if rig else (1., .01)
    e, transfer_error = _oracle(jm, jl, ks, kp, ki, td, dt)

    def derivative(_t, x):
        u = x[4]-kp*x[1]
        mech = joint_rhs(x[:4], motor, joint, x[5] if ipf else u, -tl)
        dz = ki*(ref-x[1])
        return np.append(mech, [dz, (u-x[5])/td] if ipf else [dz])

    state = np.zeros(6 if ipf else 5)
    y = np.zeros(len(e))
    count = 6000 if disturbance else 3000
    rows = np.empty((count+1, len(COLUMNS)))
    worst = np.zeros(len(STATE_KEYS))
    for k in range(count+1):
        tl = -1. if disturbance and k >= 3000 else 0.
        y[-2:] = ref, tl
        u = state[4]-kp*state[1]
        torque = state[5] if ipf else u
        shaft = joint_terms(state[:4], joint)[3]
        row = rows[k]
        row[:] = [k*dt, ref, tl, -tl, *state[:4], shaft, state[4], u, torque, y[0], y[1]]
        ideal_u = y[3]-kp*y[0]
        reference = [y[4]+y[2]/ks, y[0], y[4], y[1], y[2], y[3], ideal_u,
                     y[5] if ipf else ideal_u]
        worst = np.maximum(worst, abs(row[4:12]-reference))
        if k < count:
            state = rk4(derivative, k*dt, state, dt)
            y = e @ y
    if not np.all(worst <= TOL):
        raise ValueError(f"joint vs expm mismatch {worst}")
    speeds = rows[:3001, [5, 7]]
    outside = np.flatnonzero(np.max(abs(speeds-ref), axis=1) > .05*ref)
    peak = int(np.argmax(speeds[:, 1]))
    result = dict(
        trace=stream(COLUMNS, rows, "solver_samples"),
        gains=g, gains_source="Table 3 literal" if printed else (
            "Eqs. 28–36" if ipf else "Eqs. 13–16"),
        jm_kg_m2=jm, jl_kg_m2=jl, ks_nm_per_rad=ks, inertia_ratio=r, wa_rad_s=wa, dt_s=dt,
        max_abs_expm_error=dict(zip(STATE_KEYS, worst.tolist(), strict=True)),
        max_scaled_transfer_error=transfer_error, pole_coefficient_error=defect,
        peak_load_rad_s=float(speeds[peak, 1]), peak_time_s=peak*dt,
        settled_both_5pct_s=None if outside[-1] == 3000 else (int(outside[-1])+1)*dt,
    )
    if disturbance:
        result["unit_opposing_step_min_load_rad_s"] = float(rows[3000:, 7].min())
    return result


def _figure(run, number, box, peak, end):
    """Publisher plot comparison, never used to adjust parameters."""
    x0, x1, y0, y12 = box
    px, py = peak
    time = (px-x0)*end/(x1-x0)
    speed = (y0-py)*1.2/(y0-y12)
    dt, dw = run["peak_time_s"]-time, run["peak_load_rad_s"]-speed
    url = ("https://mdpi-res.com/machines/machines-13-00573/article_deploy/html/images/"
           f"machines-13-00573-g{number:03}.png")
    return dict(figure=number, url=url, axis_x0_xend_y0_y12_px=list(box),
                load_peak_xy_px=list(peak),
                plot_end_s=end, approx_peak_time_s=time, approx_peak_rad_s=speed,
                delta_s=dt, delta_rad_s=dw,
                within_pixel_band=abs(dt) <= 4*end/(x1-x0) and abs(dw) <= 3*1.2/(y0-y12))


def probe():
    # Also check the gain conflict exactly without Lean or floating-point roots.
    exact = Fraction(7, 4)**3
    if not Fraction(".5215")**4 < Fraction("1.521523")**4 < exact < Fraction("1.521524")**4:
        raise ValueError("unexpected normalized KP interval")
    runs = {}
    for a, peak in zip(TABLE3, ((272, 101.5), (275, 112), (276, 125)), strict=True):
        for printed in (False, True):
            run = _case(1., .75, .75, a, True, printed=printed)
            run["plot"] = _figure(run, 6, (101, 958, 709, 32), peak, 30)
            if run["plot"]["within_pixel_band"] == printed or (
                    printed and not run["peak_load_rad_s"] > 1.2):
                raise ValueError("Figure 6 gain counterexample changed")
            runs[f"fig6_{int(a*100)}_" + ("table" if printed else "equation")] = run
    for ipf, label in ((False, "ip"), (True, "ipf")):
        for r in (.5, .75, 1.):
            if ipf and r == .75:  # already in Fig. 6
                continue
            run = _case(1., r, r, .95, ipf, disturbance=r == 1.)
            if r == 1.:
                run["plot"] = (_figure(run, 11, (104, 950, 724, 52), (201, 159), 60) if ipf
                               else _figure(run, 10, (108, 967, 721, 41), (183, 56.5), 60))
                if not run["plot"]["within_pixel_band"]:
                    raise ValueError("Figure 10/11 pre-disturbance peak mismatch")
            runs[f"normalized_{int(100*r)}_{label}"] = run
        for name, (jm, ip_time, ipf_time) in RIG.items():
            for a in TABLE3:
                run = _case(jm, .00013, 2.33, a, ipf, rig=True)
                run["table7_reported_reference_s"] = ipf_time if ipf else ip_time
                runs[f"table6_{name}_{int(100*a)}_{label}"] = run
    nodes = [
        _node("ports", None, "Reference and disturbance", DOI + " Figs. 2, 6, 10–11",
              "load_nm = −TL", [], []),
        _node("speed", None, "IP or IPF", DOI + " Fig. 2", "dz/dt=KI(r−ωm), u=z−KPωm", [], []),
        _node("drive", "speed", "Ideal torque", DOI + " Eqs. 4, 17",
              "IP Tm=u or IPF Td*dTm/dt=u−Tm", [], []),
        _node("joint", None, "Lossless two-inertia shaft", "oeal.multiphysics.joint_rhs",
              "Eq. 1, Ts=Ks(θm−θL)", [_param("gear ratio", 1, "1")], []),
        _node("oracle", None, "Independent reference", "scipy.linalg.expm",
              "Shaft torque coordinates, Eqs. 4–6 and 17–19", [], []),
    ]
    owners = {**dict.fromkeys(COLUMNS[:4], "ports"), **dict.fromkeys(COLUMNS[4:9], "joint"),
              "integral_nm": "speed", "command_nm": "speed", "motor_nm": "drive",
              **dict.fromkeys(COLUMNS[12:], "oracle")}
    return dict(
        doi=DOI, url=URL, correction_doi="10.3390/machines14121507",
        title="Design Technique on Speed Control Combined with an Inertial Element "
              "for Vibration Suppression",
        scope="Continuous IP and IPF, normalized steps and Table 6 ideal-torque sensitivity.",
        settings=dict(initial="all zero", clock="continuous native RK4, dt_s per run",
                      sample="Right-limit inputs, states and torques, endpoint included",
                      normalized_jm_base_kg_m2=1., normalized_wa_rad_s=1.,
                      normalized_disturbance="R=1 only. TL=−1 N*m unit probe from t=30 s.",
                      printed_table3={str(k): list(v) for k, v in TABLE3.items()},
                      table3_columns=["zeta2", "radius_rad_s", "td_s", "ki_per_s2", "kp_per_s"]),
        checks=dict(kp_fourth_power=str(exact), table_kp_per_s=.521,
                    design_kp_per_s=runs["fig6_75_equation"]["gains"]["kp_nms_per_rad"],
                    expm_abs_limit_si=TOL, transfer_and_design_limit=1e-10,
                    peak_pixel_tolerance_xy=[4, 3], formula_peak_checks=5, printed_mismatches=3),
        runs=runs, nodes=nodes, owners=owners,
        targets={"reference_rad_s": ["speed", "oracle"], "motor_speed_rad_s": ["speed"],
                 "command_nm": ["drive"], "motor_nm": ["joint"], "load_nm": ["joint"],
                 "paper_tl_nm": ["oracle"]},
        limitations=[
            "Table 3 KP/Jm conflicts with Eqs. 30 and 33. Its three literal runs are negatives.",
            "Figure peaks are approximate pixel readings. Disturbance magnitude is unknown.",
            "Section 6 omits zeta1 and raw data. Sweep published settings until 0.3 s only. "
            "No experimental settling-time match, electrical loop, sensing or hardware claim.",
        ],
    )

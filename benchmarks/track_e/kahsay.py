"""Kahsay et al. (2025) §4. See examples/paper/track_e_kahsay.md for scope."""

import numpy as np

from benchmarks.track_e.joint import ideal_joint
from oeal.model_view import _node, _param
from oeal.multiphysics import joint_rhs, joint_terms, rk4
from oeal.studies import stream

DOI = "10.3390/en18081914"
URL = "https://www.mdpi.com/1996-1073/18/8/1914"
T1, TC, DT = 0.203, 0.0026, 0.0005
T2_CASES = (0.285, 0.570, 0.855)
REF, LOAD, EVENT, LAST = 0.5, 0.65, 3000, 6000
# Table 5 in kp, ki, k1, k4 order. §4 reports f7 only.
F5 = (22.0623, 124.0488, -0.0380, -0.0019)
F7 = (21.9292, 121.84, -0.0481, -0.0010)
F9 = (21.2853, 121.84, -0.0394, -0.0023)
# Sensitivity ONLY. Derugo et al., DOI 10.15199/48.2025.06.19, pp. 114–115.
XI, W, A, P = 1., 30., 1., 90.
# Tables 2–4, f7, ordered by motor speed, load speed, shaft torque, motor torque.
TABLES = [[.0034, .0044, .0291, .0379], [.0030, .0030, .0166, .0203],
          [.0060, .0068, .0709, .0769]]
COLUMNS = ["time_s", "reference_rad_s", "load_nm", "motor_rad", "load_rad",
           "motor_speed_rad_s", "load_speed_rad_s", "shaft_nm", "motor_torque_nm",
           "integral_nm", "rate_term_nm"]
EST = ["est_speed_rad_s", "est_shaft_nm"]
OWNERS = dict(zip(COLUMNS + EST, ["schedule"]*3 + ["joint"]*5 + ["pi"]*3 + ["dob"]*2,
                  strict=True))
COMMON = {"reference_rad_s": ["pi"], "load_nm": ["joint"]}
DIRECT = COMMON | {"motor_speed_rad_s": ["pi"], "load_speed_rad_s": ["pi"],
                   "shaft_nm": ["pi"], "motor_torque_nm": ["joint"]}
DOB = COMMON | {"motor_speed_rad_s": ["pi", "dob"], "motor_torque_nm": ["joint", "dob"],
                "est_shaft_nm": ["pi"], "rate_term_nm": ["pi"]}
# Observed edge pixels per panel, in T2 order. Crop boxes are [x0,x1) × [y0,y1).
PIXELS = {
    "motor_min_pu": ("9c", (222, 243, 391, 410), [(230, 406), (233, 403), (236, 402)]),
    "load_min_pu": ("9d", (695, 709, 390, 421), [(700, 419), (702, 411), (705, 408)]),
    "start_peak_pu": ("10c", (75, 95, 381, 518), [(79, 494), (82, 438), (84, 390)]),
    "loaded_peak_pu": ("10c", (220, 249, 480, 560), [(229, 517), (233, 523), (237, 525)]),
    "start_shaft_pu": ("10d", (548, 564, 381, 548), [(552, 524), (555, 467), (558, 419)]),
    "loaded_shaft_pu": ("10d", (695, 721, 480, 560), [(702, 518), (706, 525), (710, 527)]),
}


def pole_gains(t2):
    """Eqs. 2–5, exact-state comparator retuned per inertia in the sensitivity case."""
    kp = 4 * XI * W**3 * T1 * t2 * TC
    ki = W**4 * T1 * t2 * TC
    k1 = (2 + 4*XI**2)*W**2*T1*TC - ki*TC - T1/t2 - 1
    k4 = 4*XI*W*T1*TC - kp*TC
    return kp, ki, k1, k4


def corrections():
    """Eqs. 6–8 for the sensitivity case."""
    return T1*(2*A + 1)*P, -T1*(2*A + 1)*P**2, -T1*P**3


def observer(speed, torque, estimates, *, printed=False):
    """Eq. 1 observer hypothesis. Literal Fig. 4 input placement is a negative check."""
    h, m, d = estimates
    v = speed - h
    q1, q2, q3 = corrections()
    return ((q1*v - m + (0 if printed else torque)) / T1,
            d + q2*v + (torque if printed else 0), q3*v)


def _native(t2, gains, dob, subdivisions=1):
    # Reporting bases 1 rad/s, 1 N m. OEAL's mechanical port takes opposing load.
    motor, joint = ideal_joint(T1, t2, 1/TC)
    kp, ki, k1, k4 = gains
    state = np.zeros(8 if dob else 5)  # OEAL joint, torque integral, optional h,m,d
    samples = np.empty((LAST + 1, len(COLUMNS) + (len(EST) if dob else 0)))

    def outputs(x):
        _, _, rate, shaft = joint_terms(x[:4], joint)
        m, d = x[6:] if dob else (shaft, rate * joint.stiffness_nm_per_rad)
        torque = kp*(REF - x[1]) + x[4] - k1*m - k4*d
        return shaft, torque, k4*d

    def rhs(_t, x):
        torque = outputs(x)[1]
        motion = joint_rhs(x[:4], motor, joint, torque, load)
        estimates = observer(x[1], torque, x[5:]) if dob else ()
        return np.array([*motion, ki*(REF - x[1]), *estimates])

    for i in range(LAST + 1):
        load = LOAD if i >= EVENT else 0.
        shaft, torque, term = outputs(state)
        samples[i] = [i*DT, REF, load, state[0], state[2], state[1], state[3], shaft,
                      torque, state[4], term, *state[5:7]]
        # All four stages use the interval's load, even the left limit at the jump.
        if i < LAST:
            h = DT/subdivisions
            for j in range(subdivisions):
                state = rk4(rhs, i*DT + j*h, state, h)
    return samples


def _reference(t2, gains, dob, load=LOAD):
    """Independent exponential in Eq. 1 coordinates. Innovation removes me from the DOB."""
    from scipy.linalg import expm

    kp, ki, k1, k4 = gains
    # Coordinates w1, w2, ms, I, reference, opposing load, optional innovation, m, d.
    n = 9 if dob else 6
    matrix = np.zeros((n, n))
    matrix[1, [2, 5]] = [1/t2, -1/t2]
    matrix[2, :2] = [1/TC, -1/TC]
    matrix[3, [0, 4]] = [-ki, ki]
    drive, term = np.zeros((2, n))
    drive[[0, 3, 4]] = [-kp, 1., kp]
    if dob:
        drive[7] = -k1
        term[8] = k4
        matrix[6, [2, 6, 7]] = [-1/T1, -3*P, 1/T1]  # (s+p)^3 for a=1
        matrix[7, [6, 8]] = [-3*T1*P**2, 1]
        matrix[8, 6] = -T1*P**3
    else:
        drive[2] = -k1
        term[:2] = [k4/TC, -k4/TC]
    drive -= term
    matrix[0] = drive/T1
    matrix[0, 2] -= 1/T1
    transition = expm(matrix * DT)
    x = np.zeros((LAST + 1, n))
    x[0, 4] = REF
    for i in range(LAST):
        if i == EVENT:
            x[i, 5] = load
        x[i+1] = transition @ x[i]
    values = [x[:, :3], x @ drive, x[:, 3], x @ term]
    if dob:
        values.extend([x[:, 0] - x[:, 6], x[:, 7]])
    return np.column_stack(values)


def check_renders(fig9, fig10):
    """Optional independent readback of the cited RGBA/RGB renders as NumPy arrays."""
    for panel, (x0, x1, y0, y1), pixels in PIXELS.values():
        speed = panel.startswith("9")
        source = fig9 if speed else fig10
        if source.shape[:2] != (1000, 864 if speed else 859):
            raise ValueError("unexpected publisher render size")
        r, g, b = source[y0:y1, x0:x1, :3].astype(int).transpose(2, 0, 1)
        colors = [(b > 130) & (b - np.maximum(r, g) > 90), np.maximum.reduce([r, g, b]) < 65,
                  (r > 130) & (r - np.maximum(g, b) > 90)]
        for (x, y), mask in zip(pixels, colors, strict=True):
            rows = np.nonzero(mask)[0]
            if not mask[y-y0, x-x0] or y != y0 + (rows.max() if speed else rows.min()):
                raise ValueError(f"unexpected Fig. {panel} edge at ({x}, {y})")


def _figure_checks(metrics, multiple):
    """Approximate extrema, not author samples. Details in the source notes."""
    result = {}
    for key, (panel, crop, pixels) in PIXELS.items():
        x, y = pixels[multiple-1]
        scale = .5/218.5 if panel.startswith("9") else 2.5/227
        estimate = (608.5 - y)*scale
        diff = metrics[key] - estimate
        result[key] = dict(panel=panel, crop=list(crop), pixel=[x, y], approximate_pu=estimate,
                           radius_pu=2*scale, delta_pu=diff, inside=abs(diff) <= 2*scale)
    return result


def _preflight():
    estimates = (REF, LOAD, 0.)
    printed = observer(REF, LOAD, estimates, printed=True)
    candidate = observer(REF, LOAD, estimates)
    if candidate != (0, 0, 0) or printed != (-LOAD/T1, LOAD, 0):
        raise ValueError("observer equilibrium witness changed")
    q1, q2, q3 = corrections()
    np.testing.assert_allclose([1, q1/T1, -q2/T1, -q3/T1], np.poly([-90.]*3), rtol=1e-10)
    for t2 in T2_CASES:
        kp, ki, k1, k4 = pole_gains(t2)
        d = T1*t2*TC
        coeffs = [1, (kp + k4/TC)/T1, ((1+k1)*t2 + T1 + ki*t2*TC)/d, kp/d, ki/d]
        np.testing.assert_allclose(coeffs, np.poly([-30.]*4), rtol=1e-10)
    return dict(fig4_printed_residual=list(printed), eq1_candidate_residual=list(candidate),
                eq2_to_5_target=[1, 120, 5400, 108000, 810000],
                eq6_to_8_target=[1, 270, 24300, 729000], expm_abs_limit=1e-5, eq25=[])


def probe():
    checks = _preflight()
    runs = {}
    for multiple, t2 in enumerate(T2_CASES, 1):
        measured = {}
        cases = {"f7_exact": F7, "companion_dob": F7, "companion_pole": pole_gains(t2),
                 "f5_exact": F5, "f9_exact": F9}
        for branch, gains in cases.items():
            dob = branch == "companion_dob"
            columns = COLUMNS + (EST if dob else [])
            reference = _reference(t2, gains, dob)
            raw = _native(t2, gains, dob)
            errors = np.max(abs(raw[:, 5:] - reference), axis=0)
            if not np.isfinite(raw).all() or not np.all(errors < checks["expm_abs_limit"]):
                raise ValueError(f"{branch} T2={t2} independent check failed: {errors}")
            if dob and multiple == 1:
                fine = _native(t2, gains, dob, subdivisions=2)
                ratio = np.max(abs(fine[:, 5:] - reference)) / np.max(errors)
                wrong = _reference(t2, gains, dob, load=-LOAD)
                delta = np.max(abs(raw[:, 6] - wrong[:, 1]))
                if not (0 < ratio < .15 and delta > .05):
                    raise ValueError("step-halving or load-polarity check failed")
                checks.update(halving_ratio=float(ratio), reversed_load_speed_delta_pu=float(delta))
            metrics = dict(start_peak_pu=float(raw[:EVENT, 8].max()),
                           loaded_peak_pu=float(raw[EVENT:, 8].max()),
                           start_shaft_pu=float(raw[:EVENT, 7].max()),
                           loaded_shaft_pu=float(raw[EVENT:, 7].max()),
                           motor_min_pu=float(raw[EVENT:, 5].min()),
                           load_min_pu=float(raw[EVENT:, 6].min()))
            measured[branch] = raw[:, 5:9]
            runs[f"{branch}_{multiple}x"] = dict(
                trace=stream(columns, raw, "solver_samples"),
                t2_s=t2, gains=list(gains), companion=branch.startswith("companion"),
                owners=OWNERS | {"rate_term_nm": "dob"} if dob else {k: OWNERS[k] for k in columns},
                targets=DOB if dob else DIRECT,
                expm_abs_errors=dict(zip(columns[5:], errors.tolist(), strict=True)),
                figure_checks=_figure_checks(metrics, multiple) if gains == F7 else {},
                **metrics,
            )
        diff = abs(measured["companion_dob"] - measured["companion_pole"]).mean(axis=0)
        row = TABLES[multiple-1]
        checks["eq25"].append(dict(
            table=multiple+1, published_f7=row, conditional_mae=diff.tolist(),
            delta=(diff - row).tolist(),
        ))
    return dict(
        doi=DOI, url=URL,
        title="Design of Disturbance Observer-Based Robust Speed Control Structure for Two-Mass "
              "Drive System with the Help of Birch Optimization Algorithm",
        scope="Table 5 f7 with ideal feedback, f5/f9 gain variants and conditional "
              "companion-paper sensitivity. Bare step disagrees with Fig. 10c.",
        settings=dict(
            t1_s=T1, tc_s=TC, t2_s=list(T2_CASES), reporting_bases={"rad/s": 1., "N*m": 1.},
            initial="all zero", reference_step_pu=REF, opposing_load_pu=LOAD, load_start_s=EVENT*DT,
            duration_s=LAST*DT, integration_step_s=DT, torque_loop="ideal, unlimited",
            sample_epochs="Continuous RK4 states and instantaneous outputs including endpoint. "
                          "Right-continuous commands apply over the interval starting at each row.",
            gains_order=["kp", "ki_per_s", "k1", "k4_s"], eq25_order=COLUMNS[5:9],
            companion_only=dict(url="https://www.red.pe.org.pl/articles/2025/6/19.pdf#page=3",
                                doi="10.15199/48.2025.06.19", xi=XI, omega_per_s=W, a=A,
                                p_per_s=P, q=list(corrections())),
        ),
        checks=checks, runs=runs,
        nodes=[
            _node("schedule", None, "Speed and load steps", "§4, Figs. 9–10",
                  "unshaped speed step, right-continuous load", [_param("h", DT, "s")], []),
            _node("joint", None, "Normalized two-mass joint", "oeal.multiphysics.joint_rhs",
                  "Eq. 1, gear 1, lossless, artificial unit bases",
                  [_param("T1", T1, "s"), _param("Tc", TC, "s")], []),
            _node("pi", None, "Outer speed PI and feedback", "Fig. 3, Eqs. 2–5 or Table 5",
                  "me = kp (ref − ω1) + I − k1 m − k4 d", [], []),
            _node("dob", None, "Conditional observer and k4 scaling", "Eq. 1 + Eqs. 6–8",
                  "T1 h' = me − m + q1 v, m' = d + q2 v, d' = q3 v, rate output = k4 d", [], []),
        ],
        owners=OWNERS, targets=DIRECT,
        limitations=[
            "Artificial SI reporting bases. No electrical or hardware validation.",
            "Fig. 4's me input mixes torque with rate and fails the loaded-equilibrium check.",
            "The _exact runs use perfect estimates. Only companion_dob uses a revised observer. "
            "The two companion runs per T2 use external design settings absent in the target.",
            "Unshaped command and 0.5 ms continuous RK4 are hypotheses. Fig. 10c excludes the "
            "predicted starting peak on its shown scale. No raw author samples or BiOA replay.",
        ],
    )

"""Zhang. A cross-panel torque-port prediction and an amplitude-free recovery test."""

import math

import numpy as np

from benchmarks.track_e import zhang as paper
from benchmarks.track_e.joint import ideal_joint
from experiments.track_e_joint.drive import require
from oeal.multiphysics import joint_rhs, joint_terms, rk4

from . import plates, recovery

DOI = paper.DOI
COLUMNS = paper.COLUMNS[:12]
FRAMES = {10: (108, 967, 41, 721), 11: (104, 950, 51, 724)}
# ID, panel, native speed column, min/max, window after the event, x,y in pixels.
# Only the first feature determines a parameter. Keep the weak rebound visible.
FEATURES = [
    ("load_dip", 10, 7, "min", 0.0, 3.0, 561.5, 243),
    ("motor_dip", 10, 5, "min", 0.0, 4.0, 578.5, 191),
    ("load_rebound", 10, 7, "max", 3.0, 7.0, 612.5, 125),
    ("motor_rebound", 10, 5, "max", 4.0, 8.0, 623.0, 146),
    ("load_dip", 11, 7, "min", 0.0, 3.0, 552.0, 254),
    ("motor_dip", 11, 5, "min", 0.0, 4.0, 569.0, 219),
    ("load_rebound", 11, 7, "max", 4.0, 8.0, 613.5, 161),
]
SHA = (
    "3541d4a9542f39ea4954720a92ae96fb7c8b9e841e9af50a55c813ac70e42e1a",
    "0219dd6f68d75b9259dfa150394b1990edbbf3ffb166b621a79d6e91f2ee4aa3",
    "d8da974cf830bd4c422fb4285dfb82a732ededf8f9eccf7426d8b783e6ee45fc",
    "6b8da75ae5cd71d2552a3d439283af91a3c527a51f72f3c874b5714c91a95579",
    "49fea225919aa769aa8c8e97857486d4b85660f1b2f227e6d1e4ab92c96dd8f6",
    "8b6eefd7273d98b17878ca8e8064590e4ceffdaddf4a282c9bab5b798520ee5e",
    "01b55f18274624d83ae7b46996ff87f6b394e745792fee275af005fa645d535d",
    "172940b5e53ce3ab0fee09be5a54ff307c49df4f6495bc72a7b5ecc2f0967fb3",
)
LAWS = {
    "fig10_ip": False,
    "fig11_ipf": True,
    "reversed_ipf": True,
    "reversed_ip": False,
    **{k: k.endswith("_ipf") for k in recovery.b.CASES},
}


def observation(n, x, y):
    left, right, top, bottom = FRAMES[n]
    return (x - left) * 60 / (right - left), (bottom - y) * 1.2 / (bottom - top)


def calibration():
    """Identify a normalized opposing step from Fig. 10 alone, not a rig torque."""
    from scipy.linalg import expm

    # R = 1, Eq. 16, normalized units. [shaft, load speed, motor speed, integral, r, TL]
    a1 = 0.95
    matrix = np.array(
        [
            [0, -1, 1, 0, 0, 0],
            [1, 0, 0, 0, 0, 1],
            [-1, 0, -2 * a1 - 1 / (2 * a1), 1, 0, 0],
            [0, 0, -1, 0, 1, 0],
            [0] * 6,
            [0] * 6,
        ]
    )
    x, y = FEATURES[0][-2:]

    def infer(dx, dy):
        t, value = observation(10, x + dx, y + dy)
        free = expm(matrix * t)[1, 4]
        unit = expm(matrix * (t - 30))[1, 5]
        require(unit > 0, "incorrect load port")
        return float((free - value) / unit)

    values = [infer(i, j) for i in range(-4, 5) for j in (-3, 3)]
    return dict(
        normalized_step=infer(0, 0),
        pixel_grid_min=min(values),
        pixel_grid_max=max(values),
        definition="opposing torque / (JL * wa * reference). Fig.10 load dip only.",
    )


def setup(key, amp):
    require(key in LAWS, "unknown Zhang case")
    if key in recovery.b.CASES:
        jm, jl, ks = paper.RIG[key[:3]][0], 0.00013, 2.33
        count, on, dt, ref = 3000, 0, 0.0001, 0.0
    else:
        jm = jl = ks = 1.0
        count, on, dt, ref = 6000, 3000, 0.01, 1.0
    g = paper.design(jl / jm, 0.95, math.sqrt(ks / jl), jm, LAWS[key])
    # A basis with D = 2.5 rad/s for the incremental response. The rig input
    # remains unknown. The table inference factors it out over the whole family.
    load = (
        2.5 * jl * g["radius_rad_s"] if on == 0 else (-amp if key.startswith("reversed_") else amp)
    )
    return dict(
        jm_kg_m2=jm,
        jl_kg_m2=jl,
        ks_nm_per_rad=ks,
        period_s=dt,
        steps=count,
        event_tick=on,
        reference_rad_s=ref,
        opposing_nm=load,
        gains=g,
    )


def spec():
    cal = calibration()
    return dict(
        doi=DOI,
        url=paper.URL,
        correction="10.3390/machines14121507",
        source="Eqs.1,3–6,13–19,28–36. Figs.5,7–11,14–19 and Tables 1–7.",
        scope="Ideal torque only. Simulation amplitude conditioned on one pixel feature.",
        calibration=cal,
        frames={str(k): list(v) for k, v in FRAMES.items()},
        features=[list(x) for x in FEATURES],
        pixel_budget_xy=[4, 3],
        pole_observations=plates.PLATES,
        publisher_png={str(n): sha for n, sha in zip([10, 11, *range(14, 20)], SHA, strict=True)},
        rig_frames_bottom_top_lowest_y=[list(p) for p in recovery.PLOTS],
        table7_disturbance_ms=recovery.T7,
        earliest_ms=list(recovery.EARLIEST_MS),
        exact_frame="Normalized t=30 s step at 1 rad/s. Native load_nm = -TL.",
        rig="Increment since 0.3 s. Zero initial increment. Positive opposing step at elapsed "
        "zero. a=.95 for basis traces only. Nominal decimals and all admissible a in bounds.",
        source_gaps="Rig load, damping, controller, acquisition and raw records missing.",
        cases={k: setup(k, cal["normalized_step"]) for k in LAWS},
    )


def simulate(cfg):
    """Continuous law at every OEAL joint RK4 stage. Right-limit inputs."""
    g = cfg["gains"]
    td, ki, kp = g["td_s"], g["ki_nm_per_rad"], g["kp_nms_per_rad"]
    dt, r = cfg["period_s"], cfg["reference_rad_s"]
    motor, joint = ideal_joint(cfg["jm_kg_m2"], cfg["jl_kg_m2"], cfg["ks_nm_per_rad"])
    state = np.zeros(6 if td else 5)
    rows = np.empty((cfg["steps"] + 1, len(COLUMNS)))

    def rhs(t, x):
        command = x[4] - kp * x[1]
        mech = joint_rhs(x[:4], motor, joint, x[5] if td else command, load)
        extra = [ki * (r - x[1])]
        if td:
            extra.append((command - x[5]) / td)
        return np.append(mech, extra)

    for k in range(len(rows)):
        load = cfg["opposing_nm"] if k >= cfg["event_tick"] else 0.0
        command = state[4] - kp * state[1]
        rows[k] = [
            k * dt,
            r,
            -load,
            load,
            *state[:4],
            joint_terms(state[:4], joint)[3],
            state[4],
            command,
            state[5] if td else command,
        ]
        if k < cfg["steps"]:
            state = rk4(rhs, k * dt, state, dt)
    return rows


def check(cfg, columns, x):
    """Independent shaft-coordinate exponential including both speed ports."""
    n = cfg["steps"] + 1
    dt = cfg["period_s"]
    require(
        list(columns) == COLUMNS and x.shape == (n, len(COLUMNS)) and np.isfinite(x).all(),
        "Zhang data shape",
    )
    index = np.arange(n)
    load = cfg["opposing_nm"] * (index >= cfg["event_tick"])
    require(
        np.array_equal(x[:, 0], index * dt)
        and np.all(x[:, 1] == cfg["reference_rad_s"])
        and np.array_equal(load, x[:, 3])
        and np.array_equal(-load, x[:, 2]),
        "Zhang event",
    )
    g = cfg["gains"]
    td, ki, kp = g["td_s"], g["ki_nm_per_rad"], g["kp_nms_per_rad"]
    ks = cfg["ks_nm_per_rad"]
    mat, defect = paper._oracle(cfg["jm_kg_m2"], cfg["jl_kg_m2"], ks, kp, ki, td, dt)
    y = np.zeros((n, len(mat)))
    for k in range(n):
        y[k, -2:] = x[k, 1:3]
        if k + 1 < n:
            y[k + 1] = mat @ y[k]
    wm, wl, shaft, integral, theta_l = y[:, :5].T
    command = integral - kp * wm
    expected = np.column_stack(
        (
            theta_l + shaft / ks,
            wm,
            theta_l,
            wl,
            shaft,
            integral,
            command,
            y[:, 5] if td else command,
        )
    )
    worst = np.max(abs(x[:, 4:] - expected), axis=0)
    require(max(worst) < 2e-6 and defect < 1e-10, "Zhang independent response")
    return dict(
        expm_defects=dict(zip(COLUMNS[4:], worst.tolist(), strict=True)),
        transfer_defect=defect,
        peak_motor_nm=float(max(abs(x[:, 11]))),
        peak_shaft_nm=float(max(abs(x[:, 8]))),
    )


def features(streams):
    out = []
    for key, fig, col, kind, start, end, px, py in FEATURES:
        name = "fig10_ip" if fig == 10 else "fig11_ipf"
        x = streams[name][1]
        a = x[(x[:, 0] >= 30 + start) & (x[:, 0] <= 30 + end)]
        sample = a[(np.argmin if kind == "min" else np.argmax)(a[:, col])]
        t, y = observation(fig, px, py)
        dx, dy = observation(fig, px + 1, py - 1)
        dt, dv = dx - t, dy - y
        err_x, err_y = (sample[0] - t) / dt, (y - sample[col]) / dv
        status = "calibration" if not out else "holdout"
        if abs(y - 1) <= 3 * dv:
            status = "near_reference"
        out.append(
            dict(
                figure=fig,
                feature=key,
                role=status,
                observed_s=t,
                observed_rad_s=y,
                model_s=float(sample[0]),
                model_rad_s=float(sample[col]),
                dx_px=float(err_x),
                dy_px=float(err_y),
                inside=bool(abs(err_x) <= 4 and abs(err_y) <= 3),
            )
        )
    return out


def swing(streams, cal):
    """Distinguish dip from rebound. For fixed knots the ideal law is affine in load."""
    bounds = np.array([cal["pixel_grid_min"], cal["pixel_grid_max"]])
    scale = bounds[:, None] / cal["normalized_step"]
    tags = ("fig10_ip", "fig11_ipf")
    summary = {}
    for label, j in (("motor", 5), ("load", 7)):
        curves, metrics = {}, {}
        for key in tags:
            x = streams[key][1][3000:, j] - 1
            rev = streams["reversed_" + key.split("_")[1]][1][3000:, j] - 1
            curves[key] = (x + rev) * 0.5 + (x - rev) * 0.5 * scale
            outside = np.flatnonzero(abs(x) > 0.05)
            metrics[key] = dict(
                dip_rad_s=float(-min(x)),
                rebound_rad_s=float(max(x)),
                range_rad_s=float(np.ptp(x)),
                last_outside_s=float(outside[-1]) * 0.01,
            )
        item = {}
        # One fixed sample on the larger response beats every opposing knot at
        # BOTH endpoints, hence everywhere in between for a common amplitude.
        for name, sign, larger, other in (("dip", -1, *tags[::-1]), ("rebound", 1, *tags)):
            witness = int(np.argmax(sign * (streams[larger][1][3000:, j] - 1)))
            gap = sign * curves[larger][:, witness, None] - sign * curves[other]
            corners = np.max(sign * curves[larger], axis=1)[:, None] - np.max(
                sign * curves[other], axis=1
            )
            item[name] = dict(
                independent_corner_gaps_rad_s=corners.tolist(),
                larger=larger,
                tick_after_event=witness,
                endpoint_gaps_rad_s=np.min(gap, axis=1).tolist(),
                lower_rad_s=float(gap.min()),
                larger_on_hull=bool(gap.min() > 0),
            )
        summary[label] = dict(nominal=metrics, common_amplitude=item)
    return dict(
        outputs=summary,
        amplitude_hull=bounds.tolist(),
        sample_interval_s=[30, 60],
        scope="Affine sensitivity on 10 ms knots only. Shared step and Eq. gains.",
    )


def verify(streams):
    require(set(streams) == set(LAWS), "Zhang cases")
    inputs = spec()
    checks = {k: check(cfg, *streams[k]) for k, cfg in inputs["cases"].items()}
    read = features(streams)
    correct, wrong = (streams[k][1][3000:3301, 7] for k in ("fig11_ipf", "reversed_ipf"))
    require(correct.min() < 0.9 and wrong.max() > 1.1, "disturbance sign")
    return dict(
        cases=checks,
        figures=read,
        swing=swing(streams, inputs["calibration"]),
        pole_check=plates.report(),
        calibration=inputs["calibration"],
        reversed_peak_rad_s=float(wrong.max()),
        recovery=recovery.enclose(),
        scope="Conditional plate readings. No author gain, input or hardware inference.",
    )


def run():
    streams = {k: (COLUMNS.copy(), simulate(cfg)) for k, cfg in spec()["cases"].items()}
    return verify(streams), streams

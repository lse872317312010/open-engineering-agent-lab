"""Gierczyński Eqs. 3–4. Separate tabulated L and the derivative of interpolated flux."""

import argparse
import csv
import hashlib
import math
from itertools import product
from pathlib import Path

import numpy as np
from scipy.integrate import solve_ivp
from scipy.interpolate import RegularGridInterpolator

from benchmarks import cd_dq
from benchmarks import gier_fem_reference as g
from benchmarks.paper_replay_evidence import (
    PAPER,
    archive_stream,
    digest,
    publish,
    replay,
    reviewed,
)
from oeal.algorithm_model import compile_model
from oeal.models import MotorParameters
from oeal.multiphysics import rk4

SHA = "b9bb3a39f50321f62a8d5396e3674604af86a162f8d2f4b3eb55e51372dd4575"
NOTE = PAPER / "cd_gier.md"
COMPANION = "10.3390/en17194796"
NOTE_SHA = "42f7038ee62602b9cfcaac2d2067d6f1072007ba1469cc73cd8b96e633808941"
R, LD, LQ, PM = 0.073, 0.000617, 0.001221, 0.0752
AD, AQ, B, FAULT = 1.2e-9, 2.4e-9, 0.7e-9, 2.5e-7
W, DT = math.tau * 550 * 4 / 60, 1e-5
DELTA = ((4.0, -3.0), (-6.0, 4.0), (2.0, 2.0))
PEAK = np.array([-202.7, 146.3])
START = np.array([-101.3, 97.1])
LOOP = np.array([[-123.4, 38.4], [-20.2, 38.4], [-20.2, 131.2], [-123.4, 131.2], [-123.4, 38.4]])


def published():
    """Half-ULP intervals. Monotone corner bounds before the disk constraint."""
    d, q = PEAK
    pd, pq = PM + LD * d, LQ * q
    corners = []
    for s in product((-1.0, 1.0), repeat=5):
        x, y, p, a, b = [d, q, PM, LD, LQ] + np.array(s) * [
            0.05,
            0.05,
            0.00005,
            0.0000005,
            0.0000005,
        ]
        corners.append([(p + a * x) / y, 6 * y * (p + (a - b) * x), np.hypot(x, y)])
    c = np.array(corners)
    return dict(
        id_iq_a=PEAK.tolist(),
        psi_dq_wb=[pd, pq],
        html_11c_h=pd / q,
        independent_10_h=pq / q,
        torque_nm=6 * (pd * q - pq * d),
        radius_a=float(np.linalg.norm(PEAK)),
        rounding_interval_html_h=[c[:, 0].min(), c[:, 0].max()],
        rounding_interval_torque_nm=[c[:, 1].min(), c[:, 1].max()],
        rounding_interval_radius_a=[c[:, 2].min(), c[:, 2].max()],
        bounds="Outer intervals before radius <= 250 A. Central point inside disk.",
        companion_peak_nm=173.4,
        nominal_nm=163.0,
    )


def grids(kind):
    if kind not in ("linear", "cubic", "fault"):
        raise ValueError("unknown control")
    d, q = np.meshgrid(g.AXIS, g.AXIS, indexing="ij")
    ad, aq, b = (AD, AQ, B) if kind != "linear" else (0.0, 0.0, 0.0)
    pd = PM + LD * d - ad * d**3 - b * d * q**2
    pq = LQ * q - aq * q**3 - b * q * d**2
    cross = -2 * b * d * q + (FAULT * d if kind == "fault" else 0.0)
    arrays = (
        pd,
        pq,
        LD - 3 * ad * d**2 - b * q**2,
        LQ - 3 * aq * q**2 - b * d**2,
        cross,
        6 * (pd * q - pq * d),
    )
    return dict(zip(g.MAPS, arrays, strict=True))


def interpolator(maps):
    values = np.stack([maps[name] for name in g.MAPS], axis=-1)
    return RegularGridInterpolator((g.AXIS, g.AXIS), values, bounds_error=True)


def jac(maps, pts, cells):
    """Cell derivatives of the flux interpolant, including both one-sided limits."""
    i, j = cells.T
    u, v = ((pts + 280) / 10 - cells).T
    if np.any(cells < 0) or np.any(cells > 55) or max(abs(np.r_[u, v] - 0.5)) > 0.5000000001:
        raise ValueError("outside chosen closed cell")

    def row(a):
        d0, d1 = a[i, j], a[i + 1, j]
        e0, e1 = a[i, j + 1], a[i + 1, j + 1]
        return np.stack(
            [
                ((1 - v) * (d1 - d0) + v * (e1 - e0)) / 10,
                ((1 - u) * (e0 - d0) + u * (e1 - d1)) / 10,
            ],
            axis=1,
        )

    return np.stack([row(maps["FluxD"]), row(maps["FluxQ"])], axis=1)


def queries():
    """3136 interior points, 224 exterior edges, four corners and paired knot sides."""
    cells, xy = [], []

    def push(i, j, x, y):
        cells.append([i, j])
        xy.append([x, y])

    for i, j in product(range(56), repeat=2):
        push(i, j, 0.37, 0.61)
    for i in range(56):
        for k, f in ((0, 0), (55, 1)):
            push(k, i, f, 0.61)
            push(i, k, 0.37, f)
    for i, j in product((0, 55), repeat=2):
        push(i, j, i / 55, j / 55)
    for k in range(1, 56):
        for i, f in ((k - 1, 1), (k, 0)):
            push(i, 22, f, 0.61)
        for j, f in ((k - 1, 1), (k, 0)):
            push(32, j, 0.37, f)
    c = np.array(cells)
    return (c + xy) * 10 - 280, c


def differential(root, name, maps, ref):
    pts, cells = queries()
    actual = jac(maps, pts, cells)
    z = ref(pts)
    # Wholly within the selected cell. Never take a centered difference over a knot.
    step = np.where((pts + 280) / 10 - cells < 0.5, 0.5, -0.5)
    fd = np.stack(
        [(ref(pts + step * np.eye(2)[k])[:, :2] - z[:, :2]) / step[:, k, None] for k in range(2)],
        axis=2,
    )
    delta = actual - z[:, [2, 4, 4, 3]].reshape(-1, 2, 2)
    reciprocity = actual[:, 0, 1] - actual[:, 1, 0]
    equiv = 6 * (z[:, 0] * pts[:, 1] - z[:, 1] * pts[:, 0]) - z[:, 5]
    err = np.max(abs(actual - fd), axis=(1, 2))
    path = root / f"{name}_cells.csv"
    # Corrections and coordinates only. No archive of the original surfaces.
    np.savetxt(
        path,
        np.c_[pts, cells, step, err, delta.reshape(-1, 4), reciprocity, equiv],
        delimiter=",",
        comments="",
        header="d_a,q_a,cell_d,cell_q,fd_d_a,fd_q_a,"
        "fd_error_h,j_minus_Ldd_h,j_minus_Ldq_h,j_minus_Lqd_h,j_minus_Lqq_h,"
        "reciprocity_error_h,interpolation_torque_error_nm",
    )
    out = dict(
        file=path.name,
        sha256=digest(path),
        knot_side_jump_h=float(np.max(abs(np.diff(actual[-220:].reshape(110, 2, 2, 2), axis=1)))),
    )
    for key, idx in (
        ("interior", slice(0, 3136)),
        ("boundary", slice(3136, 3364)),
        ("knot", slice(3364, None)),
        ("disk", np.linalg.norm(pts, axis=1) <= 250),
    ):
        out[key] = dict(
            count=len(err[idx]),
            fd_max_h=max(err[idx]),
            jacobian_minus_L_h=g.summarize(delta[idx]),
            reciprocity_h=g.summarize(reciprocity[idx]),
            torque_interpolation_nm=g.summarize(equiv[idx]),
        )
    return out


def chain(maps, ref, path):
    """Integrate L di and J_flux di along the polyline, splitting on every grid crossing."""
    path = np.asarray(path)
    if np.max(abs(path)) > 280 or not np.isfinite(path).all():
        raise ValueError("outside map")
    nodes, weights, link = [], [], []
    for j, (x, y) in enumerate(zip(path[:-1], path[1:], strict=True)):
        step = y - x
        cuts = [0.0, 1.0]
        for k in range(2):
            if step[k] != 0:
                fractions = (np.array(g.AXIS) - x[k]) / step[k]
                cuts.extend(fractions[(fractions > 0) & (fractions < 1)])
        cuts = sorted(set(cuts))
        for a, b in zip(cuts[:-1], cuts[1:], strict=True):
            for s in (-1.0, 1.0):
                nodes.append(x + ((a + b) / 2 + s * (b - a) / math.sqrt(12)) * step)
                weights.append(step * (b - a) / 2)
                link.append(j)
    nodes = np.array(nodes)
    cells = np.minimum(55, np.floor((nodes + 280) / 10).astype(int))
    J = jac(maps, nodes, cells)
    L = ref(nodes)[:, [2, 4, 4, 3]].reshape(-1, 2, 2)

    def integrate(matrix):
        out = np.zeros((len(path), 2))
        np.add.at(out, np.array(link) + 1, np.einsum("nij,nj->ni", matrix, np.array(weights)))
        return np.cumsum(out, axis=0)

    flux = ref(path)[:, :2]
    exact = flux - flux[0]
    jdiff, ldiff = integrate(J), integrate(L)

    def norm(z):
        return float(max(np.linalg.norm(z, axis=1)))

    return np.c_[exact, jdiff, ldiff], dict(
        subsegments=len(nodes) // 2,
        jacobian_error_wb=norm(jdiff - exact),
        L_error_wb=norm(ldiff - exact),
        L_final_gap_wb=(ldiff[-1] - exact[-1]).tolist(),
    )


def measured(root, maps, rows):
    """Index the original offline records and their exact cells without copying them."""
    pts = np.array([[r["id"], r["iq"]] for _, _, r in rows])
    z = interpolator(maps)(pts)
    cells = np.minimum(55, np.floor((pts + 280) / 10).astype(int))
    jerr = jac(maps, pts, cells) - z[:, [2, 4, 4, 3]].reshape(-1, 2, 2)
    gap = np.array([[r["dflux"], r["qflux"]] for _, _, r in rows]) - z[:, :2]
    path = root / "measured_cells.csv"
    with path.open("x", newline="") as out:
        writer = csv.writer(out)
        writer.writerow(
            [
                "quadrant",
                "row",
                "cell_d",
                "cell_q",
                "six_corners_sha256",
                "flux_gap_norm_wb",
                "jacobian_gap_max_h",
                "inside_disk",
            ]
        )
        for k, (quad, n, _) in enumerate(rows):
            i, j = cells[k]
            block = np.array([maps[key][i : i + 2, j : j + 2] for key in g.MAPS], dtype="<f8")
            writer.writerow(
                [
                    quad,
                    n,
                    i,
                    j,
                    hashlib.sha256(block.tobytes()).hexdigest(),
                    np.linalg.norm(gap[k]),
                    np.max(abs(jerr[k])),
                    int(np.linalg.norm(pts[k]) <= 250),
                ]
            )
    return dict(
        file=path.name,
        sha256=digest(path),
        count=len(pts),
        offgrid=int(np.any(pts % 10 != 0, axis=1).sum()),
        jacobian_minus_L_h=g.summarize(jerr),
        flux_gap_wb=g.summarize(gap),
        index="Zero-based d,q lower cell. SHA256 of 6 x 2 x 2 C-order <f8 corners.",
    )


def check_point(x, u):
    if (
        not np.isfinite([*x, *u]).all()
        or np.linalg.norm(x) > 250
        or np.linalg.norm(u) > 600 / math.sqrt(3)
    ):
        raise ValueError("outside drive envelope")


def simulate(root, name, maps, ref, src, spec):
    model = compile_model(spec, src)

    # Independent off-grid interpolator, implicit linear solve and adaptive integration.
    def other(x, u):
        check_point(x, u)
        pd, pq, dd, qq, cross, _ = ref(x)[0]
        return np.linalg.solve([[dd, cross], [cross, qq]], u - R * x + W * np.array([pq, -pd]))

    def slope(t, x):
        check_point(x, u)
        point = g.sample(maps, *x, W, R, *u)
        out = model.step(point, model.initial_state)["outputs"]
        return np.array([out["dd"], out["dq"]])

    pd, pq = ref(START)[0, :2]
    base = R * START + W * np.array([-pq, pd])
    x = START.copy()
    path = [x]
    fine = START.copy()
    alternate = START.copy()
    canonical = START.copy()
    exponential = START.copy()
    linear = MotorParameters(R, LD, LQ, PM, 4, 0.002)
    exact = cd_dq.matrix(linear, W, DT)
    raw, inputs, oracle = [], [], []
    peak = err = half = canonical_error = analytic_error = 0.0
    for delta in DELTA:
        u = base + delta
        solution = solve_ivp(
            lambda t, i, hold=u: other(i, hold),
            (0.0, 200 * DT),
            alternate,
            method="DOP853",
            rtol=1e-12,
            atol=1e-13,
            t_eval=np.arange(1, 201) * DT,
            max_step=4 * DT,
        )
        if not solution.success or solution.y.shape != (2, 200):
            raise ValueError("reference integration failed")
        for alternate in solution.y.T:
            t = len(raw) * DT
            inputs.append(g.sample(maps, *x, W, R, *u))
            pd, pq, dd, qq, cross, _ = ref(x)[0]
            oracle.append([*other(x, u), 6 * (pd * x[1] - pq * x[0]), dd * qq - cross**2])
            end = rk4(slope, t, x, DT)
            for j in range(2):
                fine = rk4(slope, t + j * DT / 2, fine, DT / 2)
            check_point(end, u)
            if name == "linear":
                canonical = cd_dq.advance(linear, W, canonical, u, DT)
                exponential = exact @ np.r_[exponential, u, 1.0]
                canonical_error = max(canonical_error, np.linalg.norm(end - canonical))
                analytic_error = max(analytic_error, np.linalg.norm(end - exponential))
            half = max(half, np.linalg.norm(end - fine))
            err = max(err, np.linalg.norm(end - alternate))
            peak = max(peak, np.linalg.norm(end))
            raw.append([t, t + DT, *x, *u, *end, *fine, *alternate])
            path.append(end)
            x = end
    run = root / name
    receipt, cols, values = replay(run, g.SOURCE, src, spec, inputs)
    actual = np.array(values)[:, [cols.index("output." + k) for k in ("dd", "dq", "Te", "det")]]
    data, flux = chain(maps, ref, path)
    np.savetxt(
        run / "independent.csv",
        np.c_[oracle, data[1:]],
        delimiter=",",
        comments="",
        header="dd_a_s,dq_a_s,torque_nm,det_h2,end_minus_start_d_wb,end_minus_start_q_wb,"
        "int_J_d_wb,int_J_q_wb,int_L_d_wb,int_L_q_wb",
    )
    record = dict(
        receipt=receipt,
        base_v=base.tolist(),
        peak_a=peak,
        cli_max_abs_by_column=np.max(abs(actual - oracle), axis=0).tolist(),
        half_step_max_a=half,
        dop853_max_a=err,
        flux=flux,
    )
    if name == "linear":
        record.update(native_pmsm_max_a=canonical_error, expm_max_a=analytic_error)
    return record, archive_stream(
        root,
        name,
        "time_s end_s id_a iq_a ud_v uq_v end_d_a end_q_a fine_d_a fine_q_a dop_d_a dop_q_a",
        raw,
        "t and t+10 us. Voltage is dq held. Each of three steps lasts 2 ms.",
    )


def run(root, fem=None, experiment=None):
    if experiment is not None and fem is None:
        raise ValueError("supply FEM with experimental archive")
    src = reviewed(g.SOURCE, g.DOI, SHA)
    reviewed(NOTE, COMPANION, NOTE_SHA)
    spec = g.specification(src)
    controls = {name: grids(name) for name in ("linear", "cubic", "fault")}
    sources = dict(
        s5_present=fem is not None,
        observations_present=experiment is not None,
        expected_fem_sha256=g.FEM_SHA,
        expected_experiment_sha256=g.EXPERIMENT_SHA,
    )
    if fem is not None:
        controls["s5"], sources["s5_workbook_sha256"] = g.load_maps(fem)
        if experiment is not None:
            rows, sources["workbooks"] = g.observations(experiment)
    root.mkdir(parents=True, exist_ok=False)
    if experiment is not None:
        sources["measurements"] = measured(root, controls["s5"], rows)
    cases, runs, streams = {}, {}, {}
    for name, maps in controls.items():
        ref = interpolator(maps)
        metrics = differential(root, name, maps, ref)
        _, closed = chain(maps, ref, LOOP)
        runs[name], streams[name] = simulate(root, name, maps, ref, src, spec)
        cases[name] = dict(
            differential=metrics,
            loop=closed,
            min_det_h2=float(np.min(maps["Ldd"] * maps["Lqq"] - maps["Ldq,Lqd"] ** 2)),
        )
    guards = 0
    bad = grids("linear")
    bad["Ldq,Lqd"][:] = 0.002
    for fn, args in (
        (g.lookup, (bad["FluxD"], -280.01, 0.0)),
        (g.sample, (bad, 0.0, 0.0, W, R, 0.0, 0.0)),
        (check_point, ([249.0, 25.0], [1.0, 1.0])),
        (check_point, ([0.0, 0.0], [0.0, 350.0])),
    ):
        try:
            fn(*args)
        except ValueError:
            guards += 1
    anchor = published()
    checks = dict(
        rounded_conflict=anchor["rounding_interval_html_h"][1] < 0 and LQ > 0,
        guards=guards == 4,
        jacobians=all(
            v["differential"][k]["fd_max_h"] < 1e-12
            for v in cases.values()
            for k in ("interior", "boundary", "knot")
        ),
        dynamics=all(
            max(v["cli_max_abs_by_column"]) < 1e-7
            and v["dop853_max_a"] < 1e-4
            and v["half_step_max_a"] < 1e-4
            and v["peak_a"] < 250
            for v in runs.values()
        ),
        native_linear=max(runs["linear"]["expm_max_a"], runs["linear"]["native_pmsm_max_a"]) < 1e-8,
        path=all(
            cases[k]["loop"]["jacobian_error_wb"] < 1e-11
            and runs[k]["flux"]["jacobian_error_wb"] < 1e-11
            for k in runs
        ),
        nonlinear=cases["linear"]["loop"]["L_error_wb"] < 1e-11
        and cases["cubic"]["loop"]["L_error_wb"] > 1e-8,
        positive_determinant_insufficient=cases["fault"]["min_det_h2"] > 0
        and np.linalg.norm(cases["fault"]["loop"]["L_final_gap_wb"]) > 0.001,
    )
    return publish(
        root,
        __file__,
        g.DOI,
        runs,
        streams,
        dict(
            companion=COMPANION,
            companion_note_sha256=NOTE_SHA,
            source_files=sources,
            reference_sha256=digest(g.__file__),
            dq_sha256=digest(cd_dq.__file__),
            linear_h=[LD, LQ],
            psi_wb=PM,
            peak=anchor,
            loop_a=LOOP.tolist(),
            cases=cases,
            dt_s=DT,
            voltage_steps_v=DELTA,
            initial_a=START.tolist(),
            resistance_ohm=R,
            omega_rad_s=W,
            bus_v=600.0,
            current_limit_a=250.0,
            step_ticks=200,
            controls="linear extends (10) and numeric (11) over grid. Synthetic cubic subtracts "
            "ad*d^3+b*d*q^2 and aq*q^3+b*q*d^2. Fault adds f*d to the two mutual derivatives.",
            ad_aq_b_f=[AD, AQ, B, FAULT],
            spacing_a=10,
            extent_a=[-280, 280],
            algorithm="Explicit cell derivatives against in-cell 0.5 A one-sided RGI. Integral "
            "by two-point Gauss per cell on linear current segments. Held dq, RK4 vs DOP853. "
            "Only optional S5 uses official maps. No dynamic data implied.",
            rejected_constraints=guards,
        ),
        [
            "No raw dynamic drive trajectory. Author experiments and switching losses unverified.",
            "Linear and two nonlinear controls are constructed. Static S5 requires an explicit "
            "archive matching the reviewed digest. Differential and flux tables are distinct.",
            "The HTML (11c) audit and independent rearrangement cannot supply author data.",
        ],
        {key: bool(value) for key, value in checks.items()},
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("output", type=Path)
    p.add_argument("--fem", type=Path)
    p.add_argument("--experiment", type=Path)
    args = p.parse_args()
    raise SystemExit(run(args.output, args.fem, args.experiment))

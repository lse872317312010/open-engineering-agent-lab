"""Gierczyński companion FEM interpolation/differential-map compatibility witness.

Target DOI 10.3390/en17236096; companion lossless FEM DOI 10.3390/en17194796.
Exact official S5 workbook is supplied by the caller and never embedded/fetched.
This compares the actual guarded bilinear flux interpolant with the separately
interpolated differential-L table: differences are implementation-dependent, not
an error claim about original FEM or author measurements. Native and independent
ODEs run conditional applied-voltage fixtures, not recovered hardware timings.
No author dynamic measurements used. SciPy optional and loaded on execution only.
"""

import argparse
import hashlib
import json
import math
from pathlib import Path

import numpy as np

from benchmarks import gier_fem_reference as src
from oeal.algorithm_model import compile_model
from oeal.current_control import radial_limit
from oeal.multiphysics import rk4
from oeal.paper_source import ingest_source

REPO = Path(__file__).resolve().parents[1]
PINNED_SOURCES = {
    "benchmarks/gier_fem_reference.py": (
        "90058b8fe25cc26e5e93e2c22432a3c78ab9ba9654346810a324c4d6e54b1270"
    ),
    "examples/paper/gier_fem_reference.md": (
        "b9bb3a39f50321f62a8d5396e3674604af86a162f8d2f4b3eb55e51372dd4575"
    ),
    "src/oeal/algorithm_model.py": (
        "4b626f9d96cc4f3763f6da2e11defc82e1c9fd8143d8a8885c1410b8c85d5984"
    ),
    "src/oeal/multiphysics.py": (
        "093bd7a0374a262343661903f5908a4833d64a8906ba0d7c24ae35df684cbcae"
    ),
    "src/oeal/current_control.py": (
        "a8c89170cd9243892352890c0420cf34aaf6b621a5280b63f0079293ccbc9ff2"
    ),
}
FEM_SHA = "d1d1df8c2da700e2536567fbd2ea1d05bb8bba72e7dead7308c66ad37589b35a"
WORKBOOK_SHA = "cced6502d091bf78ba86174d52239891008760cd7d9ebd1632a96f3a7c0ac588"


def load_bound_maps(fem_supplement: Path):
    """Verify source pins and exact official FEM archive/workbook, then load maps."""
    for relative, expected in PINNED_SOURCES.items():
        actual = hashlib.sha256((REPO / relative).read_bytes()).hexdigest()
        if actual != expected:
            raise ValueError(f"Pinned Gier benchmark source mismatch: {relative}: {actual}")
    if hashlib.sha256(fem_supplement.read_bytes()).hexdigest() != FEM_SHA:
        raise ValueError("unexpected FEM supplement SHA-256")
    m, w = src.load_maps(fem_supplement)
    if w != WORKBOOK_SHA:
        raise ValueError("unexpected official S5 workbook SHA-256")
    return m, w


DISK = 250.0
STEP = 1e-5
R = 0.073
BUS = 600.0
P = 4
J = np.array([[0.0, -1.0], [1.0, 0.0]])
NODES = np.array(src.AXIS, dtype=float)


class Guard(ValueError):
    pass


def valid(i):
    if np.linalg.norm(i) > DISK + 1e-9:
        raise Guard("current outside source experiment disk")


def phi(m, i):
    return np.array([src.lookup(m[k], *i) for k in ("FluxD", "FluxQ")])


def L(m, i):
    a, b, c = [src.lookup(m[k], *i) for k in ("Ldd", "Lqq", "Ldq,Lqd")]
    return np.array([[a, c], [c, b]])


def jac(m, i):
    x, y = (np.asarray(i) + 280) / 10
    a, b = min(int(x), 55), min(int(y), 55)
    u, v = x - a, y - b
    out = []
    for key in ("FluxD", "FluxQ"):
        f = m[key]
        out.append(
            [
                ((1 - v) * (f[a + 1, b] - f[a, b]) + v * (f[a + 1, b + 1] - f[a, b + 1])) / 10,
                ((1 - u) * (f[a, b + 1] - f[a, b]) + u * (f[a + 1, b + 1] - f[a + 1, b])) / 10,
            ]
        )
    return np.array(out)


def torque(ph, i):
    return 1.5 * P * (ph[0] * i[1] - ph[1] * i[0])


def metric(x):
    a = np.asarray(x)
    return {"max": float(np.max(abs(a))), "rms": float(np.sqrt(np.mean(a * a)))}


def cell_audit(m, out):
    rows = []
    allpoints = []
    edge_drift = []
    circs = []
    lc = []
    torques = []
    mins = []
    closed = []
    pathcases = []
    for id0 in NODES[:-1]:
        for iq0 in NODES[:-1]:
            corners = np.array([[id0, iq0], [id0 + 10, iq0], [id0 + 10, iq0 + 10], [id0, iq0 + 10]])
            if max(np.linalg.norm(corners, axis=1)) > DISK:
                continue
            xx = np.vstack((corners, corners[:1]))
            ps = np.array([phi(m, i) for i in xx])
            ls = np.array([L(m, i) for i in xx])
            di = np.diff(xx, axis=0)
            mag = 0.5 * (ps[:-1] + ps[1:])
            # Exact for edge-linear interpolation. Unscaled co-energy line integral.
            circ = float(np.sum(mag * di))
            dl = np.einsum("nij,nj->ni", 0.5 * (ls[:-1] + ls[1:]), di)
            dtrue = np.diff(ps, axis=0)
            derror = dl - dtrue
            lcirc = dl.sum(axis=0)
            edge_drift.extend(derror.ravel())
            circs.append(circ)
            lc.extend(lcirc)
            for u in (0.1, 0.5, 0.9):
                for v in (0.1, 0.5, 0.9):
                    i = np.array([id0 + 10 * u, iq0 + 10 * v])
                    aa = jac(m, i)
                    bb = L(m, i)
                    det = np.linalg.det(aa)
                    mine = np.min(np.linalg.eigvalsh((aa + aa.T) / 2))
                    mins.append([det, mine])
                    pd = phi(m, i)
                    tgap = torque(pd, i) - src.lookup(m["Trq"], *i)
                    torques.append(tgap)
                    allpoints.append([*(aa - bb).ravel(), aa[0, 1] - aa[1, 0]])
                    rows.append([*i, *(aa - bb).ravel(), aa[0, 1] - aa[1, 0], det, mine, tgap])
            closed.append([id0, iq0, circ, *lcirc, float(np.max(abs(derror)))])
    # Large axis-aligned paths whose corners all meet the disk. Integrate across grid lines.
    for d0, q0, d1, q1 in [
        (-200, 20, -100, 140),
        (-120, -100, 100, 100),
        (-220, -50, -160, 100),
        (-80, 140, 30, 220),
    ]:
        pts = np.array([[d0, q0], [d1, q0], [d1, q1], [d0, q1], [d0, q0]], float)
        assert max(np.linalg.norm(pts, axis=1)) <= DISK

        def integr(path):
            z = np.zeros(2)
            w = 0.0
            for a, b in zip(path[:-1], path[1:], strict=True):
                n = max(abs(b - a)) / 10
                v = np.linspace(a, b, int(n) + 1)
                for x, y in zip(v[:-1], v[1:], strict=True):
                    z += 0.5 * (L(m, x) + L(m, y)) @ (y - x)
                    w += 0.5 * (phi(m, x) + phi(m, y)) @ (y - x)
            return z, w

        va, wa = integr(pts[:3])
        vb, wb = integr(pts[[0, 3, 2]])
        direct = phi(m, pts[2]) - phi(m, pts[0])
        pathcases.append(
            {
                "corners_a": pts[:-1].tolist(),
                "true_endpoint_flux_delta_wb": direct.tolist(),
                "path_d_then_q_error_wb": (va - direct).tolist(),
                "path_q_then_d_error_wb": (vb - direct).tolist(),
                "integral_l_path_difference_wb": (va - vb).tolist(),
                "flux_coenergy_loop_unscaled_j": float(wa - wb),
            }
        )
    np.savetxt(
        out / "cell_points.csv",
        rows,
        delimiter=",",
        header="id_a,iq_a,Jdd_minus_Ldd_h,Jdq_minus_Ldq_h,Jqd_minus_Lqd_h,Jqq_minus_Lqq_h,Jdq_minus_Jqd_h,det_J_h2,min_sym_J_h,torque_identity_minus_bilinear_nm",
        comments="",
    )
    np.savetxt(
        out / "cell_loops.csv",
        closed,
        delimiter=",",
        header="id0_a,iq0_a,loop_flux_coenergy_unscaled_j,loop_Ld_wb,loop_Lq_wb,max_edge_flux_delta_error_wb",
        comments="",
    )
    a = np.asarray(allpoints)
    q = np.asarray(mins)
    return {
        "cells": len(closed),
        "interior_points": len(rows),
        "jacobian_L_component_differences_h": [metric(a[:, j]) for j in range(4)],
        "jacobian_cross_reciprocity_h": metric(a[:, 4]),
        "minimum_det_J_h2": float(q[:, 0].min()),
        "minimum_sym_J_eig_h": float(q[:, 1].min()),
        "cell_unscaled_coenergy_j": metric(circs),
        "cell_integrated_L_loop_wb": metric(lc),
        "edge_L_vs_actual_flux_delta_error_wb": metric(edge_drift),
        "flux_torque_vs_direct_torque_interpolation_nm": metric(torques),
        "wide_paths": pathcases,
    }


def dynamics(m, out):
    from scipy.integrate import solve_ivp
    from scipy.optimize import root

    source = ingest_source(src.SOURCE, citation=src.DOI, source_kind="transcription")
    model = compile_model(src.specification(source), source)
    rows = []
    results = []
    for i0 in [(-96.0, 104.0), (-195.0, 122.0), (-210.0, 110.0), (-24.0, 235.0)]:
        for rpm in [550, 3000, 9000]:
            start = np.array(i0)
            valid(start)
            w = P * rpm * math.tau / 60
            target = R * start + w * J @ phi(m, start) + np.array([8.0, -6.0])
            applied = np.array(radial_limit(*target, BUS / math.sqrt(3)))
            clipped = np.linalg.norm(target - applied) > 1e-12
            max_comp = 0.0

            def f_l(_, i, w=w, applied=applied):
                nonlocal max_comp
                valid(i)
                x = src.sample(m, *i, w, R, *applied)
                y = model.step(x, model.initial_state)["outputs"]
                d = np.array([y["dd"], y["dq"]])
                max_comp = max(max_comp, float(np.max(abs(d - src.independent_derivative(x)))))
                return d

            def f_j(_, i, w=w, applied=applied):
                valid(i)
                return np.linalg.solve(jac(m, i), applied - R * i - w * J @ phi(m, i))

            def invert(y, z):
                def fn(i):
                    if np.any(abs(i) > 280):
                        raise Guard("Newton outside source square")
                    return phi(m, i) - y

                sol = root(fn, z, jac=lambda i: jac(m, i), tol=1e-11)
                if np.max(abs(fn(sol.x))) > 1e-10:
                    raise Guard("flux inversion residual")
                valid(sol.x)
                return sol.x

            # State-ODE for flux and inversion; independent from current J-ODE.
            a = b = start.copy()
            z = phi(m, start)
            t = 0.0
            status = "complete"
            max_match = 0.0
            max_diff = 0.0
            max_drift = 0.0
            max_res = 0.0
            max_t = 0.0
            for _ in range(120):
                try:
                    an = rk4(f_l, t, a, STEP)
                    bn = rk4(f_j, t, b, STEP)

                    def f_flux(_, y, b=b, applied=applied, w=w, invert=invert):
                        jj = invert(y, b)
                        return applied - R * jj - w * J @ y

                    sol = solve_ivp(
                        f_flux, (t, t + STEP), z, method="DOP853", rtol=1e-10, atol=1e-12
                    )
                    if not sol.success:
                        raise RuntimeError(sol.message)
                    zn = sol.y[:, -1]
                    cn = invert(zn, b)
                    valid(an)
                    valid(bn)
                except Guard as e:
                    status = str(e)
                    break
                res = (jac(m, a) - L(m, a)) @ f_l(t, a)
                max_res = max(max_res, float(np.max(abs(res))))
                max_match = max(max_match, float(np.max(abs(bn - cn))))
                max_diff = max(max_diff, float(np.max(abs(an - cn))))
                max_drift = max(max_drift, float(np.max(abs(phi(m, an) - zn))))
                max_t = max(max_t, abs(torque(phi(m, an), an) - torque(zn, cn)))
                rows.append(
                    [
                        *i0,
                        rpm,
                        t + STEP,
                        *target,
                        *applied,
                        int(clipped),
                        *an,
                        *bn,
                        *cn,
                        *zn,
                        *res,
                        torque(phi(m, an), an),
                        torque(zn, cn),
                    ]
                )
                a, b, z = an, bn, zn
                t += STEP
            results.append(
                dict(
                    start_a=i0,
                    rpm=rpm,
                    steps=round(t / STEP),
                    stop=status,
                    voltage_clipped=bool(clipped),
                    target_voltage_v=target.tolist(),
                    applied_voltage_v=applied.tolist(),
                    compiled_slope_oracle_max_a_s=max_comp,
                    fluxstate_vs_bilinear_jac_rk4_max_a=max_match,
                    split_L_vs_fluxstate_max_a=max_diff,
                    split_L_vs_fluxstate_max_wb=max_drift,
                    split_L_vs_fluxstate_max_torque_nm=max_t,
                    max_voltage_inconsistency_v=max_res,
                )
            )
    np.savetxt(
        out / "dynamic_trace.csv",
        rows,
        delimiter=",",
        header="id0_a,iq0_a,rpm,t_s,ud_request_v,uq_request_v,ud_applied_v,uq_applied_v,voltage_clip,id_split_L_a,iq_split_L_a,id_flux_J_a,iq_flux_J_a,id_flux_state_a,iq_flux_state_a,psi_d_state_wb,psi_q_state_wb,res_d_voltage_v,res_q_voltage_v,torque_split_l_nm,torque_flux_state_nm",
        comments="",
    )
    return results


def run_benchmark(fem_supplement: Path, output_dir: Path) -> None:
    """Replay static, dynamic and refined witnesses in a new output directory."""
    m, w = load_bound_maps(fem_supplement)
    # SciPy is required to execute; fail before creating output if absent.
    import scipy.integrate  # noqa: F401
    import scipy.optimize  # noqa: F401

    if not __debug__:
        raise ValueError("Gier benchmark requires assertions enabled for verifier")
    output_dir.mkdir(parents=True, exist_ok=False)
    static = cell_audit(m, output_dir)
    dynamic = dynamics(m, output_dir)
    summary = dict(
        source_paper="10.3390/en17236096",
        companion_doi="10.3390/en17194796",
        fem_archive_sha256=src.FEM_SHA,
        workbook_sha256=w,
        r_ohm=R,
        bus_v=BUS,
        step_s=STEP,
        static=static,
        dynamic=dynamic,
    )
    (output_dir / "summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print(
        "cells",
        static["cells"],
        "points",
        static["interior_points"],
        "dynamic_steps",
        sum(x["steps"] for x in dynamic),
    )
    refine_dynamics(m, output_dir)
    # Independent verification reloads the same authorized archive, not output data.
    check_maps, _ = load_bound_maps(fem_supplement)
    verify(check_maps, output_dir)


def refine_dynamics(m, out):
    """Independent DOP853 convergence and flux-inversion residual check."""
    from scipy.integrate import solve_ivp
    from scipy.optimize import root

    data = np.loadtxt(out / "dynamic_trace.csv", delimiter=",", skiprows=1)
    summary = json.loads((out / "summary.json").read_text())
    result = []
    records = []
    for case in summary["dynamic"]:
        a = case["start_a"]
        rpm = case["rpm"]
        tab = data[(data[:, 0] == a[0]) & (data[:, 1] == a[1]) & (data[:, 2] == rpm)]
        ts = tab[:, 3]
        u = np.asarray(case["applied_voltage_v"])
        w = P * rpm * 2 * np.pi / 60

        def rhs_l(_, i, u=u, w=w):
            valid(i)
            return np.linalg.solve(L(m, i), u - R * i - w * J @ phi(m, i))

        def rhs_j(_, i, u=u, w=w):
            valid(i)
            return np.linalg.solve(jac(m, i), u - R * i - w * J @ phi(m, i))

        def invert(y, t, ts=ts, a=a, tab=tab):
            def fn(i):
                if np.any(abs(i) > 280):
                    raise Guard("outside source square")
                return phi(m, i) - y

            seed = np.array(
                [np.interp(t, np.r_[0.0, ts], np.r_[a[ax], tab[:, 13 + ax]]) for ax in range(2)]
            )
            sol = root(fn, seed, jac=lambda i: jac(m, i), tol=1e-11)
            assert max(abs(fn(sol.x))) < 1e-10
            valid(sol.x)
            return sol.x

        def rhs_flux(t, y, u=u, w=w, invert=invert):
            return u - R * invert(y, t) - w * J @ y

        def run(fn, x, ts=ts):
            sol = solve_ivp(
                fn,
                (0.0, ts[-1]),
                x,
                t_eval=ts,
                method="DOP853",
                rtol=1e-10,
                atol=1e-12,
                max_step=STEP,
            )
            assert sol.success, sol.message
            return sol.y.T

        j = run(rhs_j, a)
        split_current = run(rhs_l, a)
        f = run(rhs_flux, phi(m, a))
        flux_current = np.array([invert(y, t) for t, y in zip(ts, f, strict=True)])
        result.append(
            dict(
                start_a=a,
                rpm=rpm,
                j_dop853_vs_fluxstate_dop853_max_a=float(np.max(abs(j - flux_current))),
                split_L_dop853_vs_fluxstate_dop853_max_a=float(
                    np.max(abs(split_current - flux_current))
                ),
                split_L_rk4_vs_dop853_max_a=float(np.max(abs(tab[:, 9:11] - split_current))),
                coarse_flux_J_rk4_vs_dop853_max_a=float(np.max(abs(tab[:, 11:13] - j))),
                coarse_fluxstate_vs_refined_fluxstate_max_a=float(
                    np.max(abs(tab[:, 13:15] - flux_current))
                ),
            )
        )
        records.extend(
            [
                [*a, rpm, t, *x, *y, *z]
                for t, x, y, z in zip(ts, split_current, j, flux_current, strict=True)
            ]
        )
    np.savetxt(
        out / "refined_dynamic.csv",
        records,
        delimiter=",",
        header="id0_a,iq0_a,rpm,t_s,id_split_L_dop853_a,iq_split_L_dop853_a,id_flux_J_dop853_a,iq_flux_J_dop853_a,id_flux_state_dop853_a,iq_flux_state_dop853_a",
        comments="",
    )
    (out / "refinement.json").write_text(json.dumps(result, indent=2) + "\n")
    print("MAX refined J vs flux", max(x["j_dop853_vs_fluxstate_dop853_max_a"] for x in result))


def verify_static_cells(m, points, loops, declared):
    """Reconstruct every retained static row and aggregate from the pinned map.

    Use independent vectorized tensor-product interpolation and in-cell numerical
    flux differences, not the producer's lookup, Jacobian, or reported metrics.
    """
    if not __debug__:
        raise ValueError("Gier benchmark requires assertions enabled for verifier")
    nodes = np.asarray(src.AXIS, dtype=float)
    offsets = np.array([[0., 0.], [10., 0.], [10., 10.], [0., 10.]])
    origins = np.stack(np.meshgrid(nodes[:-1], nodes[:-1], indexing="ij"), axis=-1).reshape(-1, 2)
    corners = origins[:, None, :] + offsets
    origins = origins[np.max(np.linalg.norm(corners, axis=2), axis=1) <= DISK]
    corners = origins[:, None, :] + offsets
    inner = np.stack(np.meshgrid([1., 5., 9.], [1., 5., 9.], indexing="ij"), axis=-1)
    queries = (origins[:, None, :] + inner.reshape(1, 9, 2)).reshape(-1, 2)
    assert points.shape == (len(queries), 10) and loops.shape == (len(origins), 6)
    assert np.isfinite(points).all() and np.isfinite(loops).all()
    np.testing.assert_array_equal(points[:, :2], queries, err_msg="static point identity")
    np.testing.assert_array_equal(loops[:, :2], origins, err_msg="static loop identity")
    tables = np.stack([m[name] for name in src.MAPS], axis=-1)

    def interpolate(i):
        i = np.asarray(i)
        assert np.isfinite(i).all() and np.all(abs(i) <= 280)
        cell = np.clip(np.searchsorted(nodes, i, side="right") - 1, 0, len(nodes) - 2)
        fraction = (i - nodes[cell]) / 10
        d, q = cell.T
        u, v = fraction.T
        values = tables[d[:, None, None] + np.arange(2)[None, :, None],
                        q[:, None, None] + np.arange(2)[None, None, :]]
        return np.einsum("ni,nj,nijk->nk", np.stack([1-u, u], axis=1),
                         np.stack([1-v, v], axis=1), values)

    def matrix(values):
        return values[:, [2, 4, 4, 3]].reshape(-1, 2, 2)

    values = interpolate(queries)
    # The nearest chosen query is 1 A from a cell boundary, so +/-0.25 A
    # probes stay in the same cell; bilinear flux is affine in each coordinate.
    steps = .25 * np.eye(2)
    jacobian = np.stack([(interpolate(queries + h)[:, :2]
                          - interpolate(queries - h)[:, :2]) / .5 for h in steps], axis=2)
    delta = (jacobian - matrix(values)).reshape(-1, 4)
    reciprocal = jacobian[:, 0, 1] - jacobian[:, 1, 0]
    determinant = np.linalg.det(jacobian)
    eig_min = np.linalg.eigvalsh((jacobian + jacobian.transpose(0, 2, 1)) / 2)[:, 0]
    torques = 1.5 * P * (values[:, 0] * queries[:, 1] - values[:, 1] * queries[:, 0])
    torque_gap = torques - values[:, 5]
    expected = np.column_stack([delta, reciprocal, determinant, eig_min, torque_gap])
    for col, tol in enumerate([5e-13] * 5 + [5e-15, 5e-13, 1e-10]):
        np.testing.assert_allclose(points[:, col + 2], expected[:, col], rtol=0, atol=tol,
                                   err_msg=f"static point property column {col + 2}")

    paths = np.concatenate([corners, corners[:, :1]], axis=1)
    corner_values = interpolate(paths.reshape(-1, 2)).reshape(-1, 5, 6)
    corner_l = matrix(corner_values.reshape(-1, 6)).reshape(-1, 5, 2, 2)
    di = np.diff(paths, axis=1)
    flux = corner_values[:, :, :2]
    l_edges = np.einsum("ncij,ncj->nci", .5 * (corner_l[:, :-1] + corner_l[:, 1:]), di)
    drift = l_edges - np.diff(flux, axis=1)
    coenergy = .5 * np.sum((flux[:, :-1] + flux[:, 1:]) * di, axis=(1, 2))
    l_loop = l_edges.sum(axis=1)
    loop_expected = np.column_stack([coenergy, l_loop, np.max(abs(drift), axis=(1, 2))])
    np.testing.assert_allclose(loops[:, 2:], loop_expected, atol=1e-12, rtol=0,
                               err_msg="static loop properties")

    def check_metric(key, data, tol=5e-13):
        item = declared[key]
        for name, expected_value in (("max", np.max(abs(data))),
                                     ("rms", np.sqrt(np.mean(data * data)))):
            assert abs(item[name] - expected_value) <= tol, f"static summary {key}.{name}"

    assert declared["cells"] == len(origins) and declared["interior_points"] == len(queries)
    for k, values_k in enumerate(delta.T):
        for name, expected_value in (("max", np.max(abs(values_k))),
                                     ("rms", np.sqrt(np.mean(values_k * values_k)))):
            assert abs(declared["jacobian_L_component_differences_h"][k][name]
                       - expected_value) <= 5e-13, "static summary Jacobian/L difference"
    check_metric("jacobian_cross_reciprocity_h", reciprocal)
    assert abs(declared["minimum_det_J_h2"] - determinant.min()) <= 5e-15
    assert abs(declared["minimum_sym_J_eig_h"] - eig_min.min()) <= 5e-13
    check_metric("cell_unscaled_coenergy_j", coenergy, 1e-12)
    check_metric("cell_integrated_L_loop_wb", l_loop, 1e-12)
    check_metric("edge_L_vs_actual_flux_delta_error_wb", drift, 1e-12)
    check_metric("flux_torque_vs_direct_torque_interpolation_nm", torque_gap, 1e-10)

    # Independently reconstruct the four wider path summaries, with each edge
    # split at every grid node and exact linear trapezoids within each segment.
    wide = [(-200, 20, -100, 140), (-120, -100, 100, 100),
            (-220, -50, -160, 100), (-80, 140, 30, 220)]
    assert len(declared["wide_paths"]) == len(wide)

    def path_integral(vertices):
        points_on_path = []
        for a, b in zip(vertices[:-1], vertices[1:], strict=True):
            n = int(np.max(abs(b-a)) / 10)
            points_on_path.extend(np.linspace(a, b, n+1)[:-1])
        points_on_path.append(vertices[-1])
        path = np.asarray(points_on_path)
        v = interpolate(path)
        increments = np.diff(path, axis=0)
        ll = matrix(v)
        return (np.einsum("nij,nj->i", .5 * (ll[:-1]+ll[1:]), increments),
                .5 * np.sum((v[:-1, :2]+v[1:, :2])*increments))

    for (d0, q0, d1, q1), case in zip(wide, declared["wide_paths"], strict=True):
        corners = np.array([[d0, q0], [d1, q0], [d1, q1], [d0, q1]])
        np.testing.assert_array_equal(case["corners_a"], corners)
        va, wa = path_integral(corners[:3])
        vb, wb = path_integral(corners[[0, 3, 2]])
        endpoint = np.diff(interpolate(corners[[0, 2]])[:, :2], axis=0)[0]
        for key, expected_value in (("true_endpoint_flux_delta_wb", endpoint),
                                    ("path_d_then_q_error_wb", va-endpoint),
                                    ("path_q_then_d_error_wb", vb-endpoint),
                                    ("integral_l_path_difference_wb", va-vb),
                                    ("flux_coenergy_loop_unscaled_j", wa-wb)):
            np.testing.assert_allclose(case[key], expected_value, rtol=0, atol=1e-12,
                                       err_msg=f"static wide path {key}")


def verify(m, out):
    """Independently recompute Green-theorem and reported trajectory checks."""
    r = json.loads((out / "summary.json").read_text())
    d = np.loadtxt(out / "cell_points.csv", delimiter=",", skiprows=1)
    loop = np.loadtxt(out / "cell_loops.csv", delimiter=",", skiprows=1)
    t = np.loadtxt(out / "dynamic_trace.csv", delimiter=",", skiprows=1)
    assert len(d) == 16740 and len(loop) == 1860 and len(t) == 1440
    verify_static_cells(m, d, loop, r["static"])
    # Green's theorem on each independently bilinear cell: area times center curl.
    e = 0.0
    e2 = 0.0
    for row in loop:
        i, j = map(int, ((row[:2] + 280) / 10))
        pd = m["FluxD"][i : i + 2, j : j + 2]
        pq = m["FluxQ"][i : i + 2, j : j + 2]
        curl = ((pq[1, :] - pq[0, :]).mean() - (pd[:, 1] - pd[:, 0]).mean()) / 10
        e = max(e, abs(100 * curl - row[2]))
        ldd = m["Ldd"][i : i + 2, j : j + 2]
        lqq = m["Lqq"][i : i + 2, j : j + 2]
        cross_l = m["Ldq,Lqd"][i : i + 2, j : j + 2]
        cd = ((cross_l[1, :] - cross_l[0, :]).mean() - (ldd[:, 1] - ldd[:, 0]).mean()) / 10
        cq = ((lqq[1, :] - lqq[0, :]).mean() - (cross_l[:, 1] - cross_l[:, 0]).mean()) / 10
        e2 = max(e2, abs(cd * 100 - row[3]), abs(cq * 100 - row[4]))
    assert e < 1e-12 and e2 < 1e-12
    assert np.max(np.linalg.norm(t[:, 6:8], axis=1)) <= 600 / np.sqrt(3) + 1e-10
    for i in (9, 11, 13):
        assert np.max(np.linalg.norm(t[:, i : i + 2], axis=1)) <= 250 + 1e-9
    for c in r["dynamic"]:
        seq = t[(t[:, 0] == c["start_a"][0]) & (t[:, 1] == c["start_a"][1]) & (t[:, 2] == c["rpm"])]
        for key, w in (
            ("fluxstate_vs_bilinear_jac_rk4_max_a", np.max(abs(seq[:, 11:13] - seq[:, 13:15]))),
            ("split_L_vs_fluxstate_max_a", np.max(abs(seq[:, 9:11] - seq[:, 13:15]))),
            ("max_voltage_inconsistency_v", np.max(abs(seq[:, 17:19]))),
            ("split_L_vs_fluxstate_max_torque_nm", np.max(abs(seq[:, 19] - seq[:, 20]))),
        ):
            assert abs(c[key] - w) < 1e-9
    fine = np.loadtxt(out / "refined_dynamic.csv", delimiter=",", skiprows=1)
    rr = json.loads((out / "refinement.json").read_text())
    assert len(fine) == 1440
    assert np.max(abs(fine[:, :4] - t[:, :4])) < 1e-14
    assert np.max(abs(fine[:, 6:8] - fine[:, 8:10])) < 5e-6
    assert np.max(abs(fine[:, 4:6] - fine[:, 8:10])) > 1.2
    for c in rr:
        q = fine[
            (fine[:, 0] == c["start_a"][0])
            & (fine[:, 1] == c["start_a"][1])
            & (fine[:, 2] == c["rpm"])
        ]
        assert (
            abs(np.max(abs(q[:, 6:8] - q[:, 8:10])) - c["j_dop853_vs_fluxstate_dop853_max_a"])
            < 1e-12
        )
        assert (
            abs(np.max(abs(q[:, 4:6] - q[:, 8:10])) - c["split_L_dop853_vs_fluxstate_dop853_max_a"])
            < 1e-12
        )
    print("PASS refined J vs flux-state agreement <5e-6 A; split-L difference >1.2 A")
    print(
        "PASS Green circulation flux",
        e,
        "L",
        e2,
        "1440 samples and reported dynamic voltage/current/torque metrics",
    )
    print("Max cell recurrence mismatch preserved; no source dynamic comparison.")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fem-supplement", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        run_benchmark(args.fem_supplement, args.output_dir)
    except ModuleNotFoundError as exc:
        if exc.name and exc.name.startswith("scipy"):
            parser.error("This optional benchmark requires SciPy.")
        raise
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

"""Boglietti 2009 Fig4 + original co-research lineage Mejuto 2010 Fig5.3/Table5.3.
Use author numerical results, one center-rise calibration, no PDF/raster export.
The 2010 related thesis is not an independent physical experiment. The 60.5 K
center is not the corrected mean 20.2 K. Uses optional SciPy/Pillow and Poppler.
No downloads, full original experiment or hardware/scientific admission.
"""

import argparse
import csv
import hashlib
import inspect
import json
import math
import re
import subprocess
import tempfile
from fractions import Fraction
from pathlib import Path

import numpy as np

B_SHA = "6ae2b3747513e57b13c220f65058351ff282827a772127233e70502bdc87e30c"
M_SHA = "f69c153a6f44a7a4e030b5355722aa9e9fc40bd4f12cee0a927a19e2fa9b2b16"
REPO = Path(__file__).resolve().parents[1]
P = 1500.0
T1 = 60.5
FAILURE_SHA = "9eae0b2238c39457a15c19d471389b241e93d34f575855ec4862b9035a013c9d"
SEALED_ARCHIVE_SHA = "44a1567138dee62266eb4778871c576fd911f98d70f401314bf02de1e4af0293"
SEALED_OUTPUTS = {
    "grid-comparison.csv": "92d70a79d812ae37609c4dabb1f44938cd1fe0c754ed111ac1927d968d20616f",
    "source-readback.csv": "5dd2f8387868e46b3d3f327073d460488cee99b2e920fd1cb72e292fec81dddf",
    "summary.json": "87163730280e6031e803c22977dce0d7fe275b6f508945bc1ff09d4c0723861c",
    "table5-3-comparison.csv": "a10ee19653b8e6f31d22eae87304cfb422546eab27a01e54e1770c8f66479d49",
}
PINS = {
    "src/oeal/multiphysics.py": "093bd7a0374a262343661903f5908a4833d64a8906ba0d7c24ae35df684cbcae",
    "src/oeal/algorithm_model.py": (
        "4b626f9d96cc4f3763f6da2e11defc82e1c9fd8143d8a8885c1410b8c85d5984"
    ),
    "examples/paper/classic_boglietti.md": (
        "f6be9d65dde3e99f569c1108f4fb84c6df9ae378fea84d74c440c2916b561aba"
    ),
    "examples/paper/classic_boglietti.json": (
        "4b2ddb337745607bd8b670864aed6227ebd76925c17cd9a900887de177c23224"
    ),
    "benchmarks/classic_paper_components.py": (
        "a5cd8b637eccf37aba84153a74f0935a707f84413219dcc3807fe430ae2199aa"
    ),
}


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def raster(pdf, page, tmp, name):
    from PIL import Image

    subprocess.run(
        [
            "pdftoppm",
            "-f",
            str(page),
            "-l",
            str(page),
            "-r",
            "220",
            "-png",
            str(pdf.resolve()),
            str(tmp / name),
        ],
        check=True,
    )
    path = next(tmp.glob(name + "-*.png"))
    return np.array(Image.open(path).convert("RGB")).astype(int), sha(path)


def source_curves(bog, mej):
    with tempfile.TemporaryDirectory() as td:
        t = Path(td)
        im0, h0 = raster(mej, 142, t, "mej")
        im1, h1 = raster(bog, 5, t, "bog")
        rows = []
        for n in range(1, 12):
            x0 = round(480 + (n - 1) * (1351 - 480) / 10)
            r, g, b = im0[1100:1733, x0 - 3 : x0 + 4].transpose(2, 0, 1)
            yy, xx = np.where((b - r > 50) & (b - g > 50) & (b > 180))
            if not len(yy):
                raise ValueError("Source curve raster extraction missing blue series")
            y0 = int(yy.min() + 1100)
            v0 = 60 - (y0 - 1192) * 50 / (1733 - 1192)
            x1 = round(264 + (n - 1) * (844 - 264) / 10)
            r, g, b = im1[238:533, x1 - 3 : x1 + 4].transpose(2, 0, 1)
            yy, xx = np.where((b - r > 35) & (b - g > 35) & (r < 100) & (g < 100))
            if not len(yy):
                raise ValueError("Source curve raster extraction missing blue series")
            y1 = float(np.median(yy) + 238)
            v1 = 60 - (y1 - 265) * 50 / (533 - 265)
            rows.append((n, x0, y0, v0, 2 * 50 / 541, x1, y1, v1, 3 * 50 / 268))
    return rows, {"mejuto_render_sha256": h0, "boglietti_render_sha256": h1}


def conduction(model, length, area, k):
    # SI normalized numeric representation: effective k*depth inferred; depth normalized to 1.
    d = dict(
        length=float(length),
        area=float(area),
        k=float(k),
        t_hot=273.15,
        t_cold=273.15,
        emissivity=0.9,
        view_factor=1.0,
        h_conv=1.0,
    )
    return 1 / model.step(d)["outputs"]["r_cond"]


def network(n, aspect, model, rk4, *, horizon=64):
    # Fixed source scale: total G at n=1 equals 1500/60.5.
    # Dimensionless shape hypotheses square and prototype x=18.5mm,y=23mm.
    kd = P / (4 * T1 * (aspect + 1 / aspect))
    gx = conduction(model, 1 / n, aspect / n, kd)
    gy = conduction(model, aspect / n, 1 / n, kd)
    bx = conduction(model, 0.5 / n, aspect / n, kd)
    by = conduction(model, 0.5 * aspect / n, 1 / n, kd)
    G = np.zeros((n * n, n * n))
    ambient = np.zeros(n * n)
    q = np.full(n * n, P / n**2)
    for i in range(n):
        for j in range(n):
            k = i * n + j
            for di, dj, g, b in [(1, 0, gx, bx), (-1, 0, gx, bx), (0, 1, gy, by), (0, -1, gy, by)]:
                ii, jj = i + di, j + dj
                if 0 <= ii < n and 0 <= jj < n:
                    G[k, k] += g
                    G[k, ii * n + jj] -= g
                else:
                    G[k, k] += b
                    ambient[k] += b
    # Independent separable discrete Poisson operator, not assembled native graph.
    if n == 1:
        S = np.array([[4.0]])
    else:
        S = np.diag([3.0] + [2.0] * (n - 2) + [3.0])
        S += np.diag(np.full(n - 1, -1.0), 1) + np.diag(np.full(n - 1, -1.0), -1)
    eig, V = np.linalg.eigh(S)
    rhs = V.T @ q.reshape(n, n) @ V
    ref = V @ (rhs / (gx * eig[:, None] + gy * eig[None, :])) @ V.T
    # Use native OEAL RK4 as *numerical relaxation*, not identified physical time;
    # author publication only supplies steady value, no thermal capacitance/time.
    lamlo = (gx + gy) * eig.min()
    lamhi = (gx + gy) * eig.max()
    scale = lamhi
    h = 2.0
    steps = math.ceil(horizon * lamhi / (h * lamlo))
    x = np.zeros(n * n)
    for k in range(steps):
        x = rk4(lambda _, y: (q - G @ y) / scale, k * h, x, h)
    er = float(max(abs(x - ref.ravel())))
    bal = abs(float(ambient @ x) - P)
    return dict(
        n=n,
        aspect=aspect,
        k_depth_effective_W_K=kd,
        steps=steps,
        native_mean_K=float(x.mean()),
        native_peak_K=float(x.max()),
        reference_mean_K=float(ref.mean()),
        reference_peak_K=float(ref.max()),
        native_ref_max_K=er,
        heat_balance_W=bal,
    )


def source_table(related_pdf):
    """Extract numeric Table 5.3 only from the verified related thesis (PDF page 150)."""
    text = subprocess.run(
        ["pdftotext", "-f", "150", "-l", "150", "-layout", str(related_pdf.resolve()), "-"],
        check=True,
        capture_output=True,
        text=True,
    ).stdout
    if "Input Copper" not in text or "Table 5.3:" not in text:
        raise ValueError("Related thesis Table 5.3 text anchors missing")
    block = text.split("Input Copper", 1)[1].split("Table 5.3:", 1)[0]
    lines = re.findall(r"^\s*(\d+)\s+(\d+)\s+(\d+\.\d+)\s+(\d+\.\d+)\s*$", block, re.M)
    if len(lines) != 10:
        raise ValueError("Related thesis Table 5.3 row count mismatch")
    return np.array(lines, dtype=float)


def table_audit(table):
    from scipy.optimize import linprog

    # Author-reported numerical results, not measured thermocouple data.
    # Two fixed calibration rows vary Fe, hold Cu constant. Rational independent exact.
    coeff = []
    for k in [2, 3]:
        a, b = [Fraction(str(table[i, k])) for i in [2, 3]]
        rfe = (b - a) / 200
        rcu = (a - 100 * rfe) / 1200
        coeff.append([float(rcu), float(rfe)])
    pred = table[:, :2] @ np.array(coeff).T
    hold = np.array([i for i in range(10) if i not in (2, 3)])
    ratio = table[:, 3] / table[:, 2]
    scalar = 0.88 * table[:, 2]
    free = np.polyfit(table[:, 2], table[:, 3], 1)
    origin = np.dot(table[:, 2], table[:, 3]) / np.dot(table[:, 2], table[:, 2])
    # Can all printed rounded data share one 2-input linear thermal transfer each?
    intervals = []
    A = table[:, :2]
    for k in [2, 3]:
        b = table[:, k]
        aub = np.r_[A, -A]
        bub = np.r_[b + 0.05, -b + 0.05]
        result = linprog([0, 0], A_ub=aub, b_ub=bub, bounds=[(0, None)] * 2, method="highs")
        item = {"column": k, "all_rows_compatible_with_rounding": bool(result.success)}
        if result.success:
            item["gain_bounds"] = []
            for j in range(2):
                q = np.eye(2)[j]
                low = linprog(q, A_ub=aub, b_ub=bub, bounds=[(0, None)] * 2, method="highs")
                high = linprog(-q, A_ub=aub, b_ub=bub, bounds=[(0, None)] * 2, method="highs")
                item["gain_bounds"].append([float(low.fun), float(-high.fun)])
        intervals.append(item)
    exact_witness = []
    for k, rcu, rfe in [(2, "0.06996", "0.04368"), (3, "0.0586425", "0.043865")]:
        residual = [
            Fraction(rcu) * int(r[0]) + Fraction(rfe) * int(r[1]) - Fraction(str(r[k]))
            for r in table
        ]
        if max(map(abs, residual)) > Fraction(1, 20):
            raise ValueError("Table 5.3 exact rounding witness mismatch")
        exact_witness.append(
            dict(column=k, cu_K_W=rcu, fe_K_W=rfe, max_abs_error_K=float(max(map(abs, residual))))
        )
    rows = [
        [i + 1, *r, *p, scalar[i], ratio[i], "calibration" if i in (2, 3) else "holdout"]
        for i, (r, p) in enumerate(zip(table, pred, strict=True))
    ]
    return rows, dict(
        two_row_gains_K_W=coeff,
        holdout_max_abs_error_K=np.max(abs(pred[hold] - table[hold, 2:]), axis=0).tolist(),
        scalar_point88_max_abs_error_K=float(max(abs(scalar - table[:, 3]))),
        ratio_range=[float(min(ratio)), float(max(ratio))],
        fitted_free_slope_intercept=free.tolist(),
        fitted_zero_intercept_slope=float(origin),
        rounding_feasibility=intervals,
        exact_rational_rounding_witness=exact_witness,
    )


def verify_inputs(source_pdf, related_pdf):
    if sha(source_pdf) != B_SHA:
        raise ValueError("Exact Boglietti 2009 source PDF SHA-256 mismatch")
    if sha(related_pdf) != M_SHA:
        raise ValueError("Exact related Mejuto 2010 thesis PDF SHA-256 mismatch")
    for name, digest in PINS.items():
        if sha(REPO / name) != digest:
            raise ValueError(f"OEAL source pin mismatch: {name}")


def native_bindings():
    from benchmarks.classic_paper_components import load
    from oeal.algorithm_model import compile_model
    from oeal.multiphysics import rk4

    for function, relative in (
        (load, "benchmarks/classic_paper_components.py"),
        (compile_model, "src/oeal/algorithm_model.py"),
        (rk4, "src/oeal/multiphysics.py"),
    ):
        if Path(inspect.getfile(function)).resolve() != (REPO / relative).resolve():
            raise ValueError(f"Imported OEAL function is not from pinned checkout: {relative}")
    return load("boglietti"), rk4


def failure_receipt(model, rk4):
    case = network(1, 1.0, model, rk4, horizon=36)
    # Independent exact scalar oracle: x' = normalized steady error, h=2.
    # Classical RK4 stability polynomial at -2 is exactly 1/3; 18 steps.
    amplification = Fraction(1, 3) ** 18
    expected_error = float(Fraction(121, 2) * amplification)
    expected_balance = float(Fraction(1500) * amplification)
    expected_native = T1 - expected_error
    expected_conductance = P / (8 * T1)
    if not (
        case["steps"] == 18
        and case["n"] == 1
        and case["aspect"] == 1.0
        and math.isclose(case["k_depth_effective_W_K"], expected_conductance, abs_tol=1e-12)
        and all(
            math.isclose(case[k], expected_native, rel_tol=0, abs_tol=1e-12)
            for k in ("native_mean_K", "native_peak_K")
        )
        and all(case[k] == T1 for k in ("reference_mean_K", "reference_peak_K"))
        and math.isclose(case["native_ref_max_K"], expected_error, rel_tol=0, abs_tol=1e-12)
        and math.isclose(case["heat_balance_W"], expected_balance, rel_tol=0, abs_tol=1e-11)
        and case["native_ref_max_K"] >= 1e-9
        and case["heat_balance_W"] >= 1e-7
    ):
        raise ValueError("Expected horizon-36 numerical relaxation failure not reproduced")
    return dict(
        horizon=36,
        passed=False,
        case=case,
        next_horizon=64,
        scope="Numerical relaxation only; no physical time or measured transient.",
        calibration_scope="60.5 K single-node center; corrected mean 20.2 K.",
    )


def run(source_pdf, related_pdf, o):
    verify_inputs(source_pdf, related_pdf)
    if o.exists() or o.is_symlink():
        raise FileExistsError(f"Output directory must be fresh: {o}")
    model, rk4 = native_bindings()
    o.mkdir(parents=True, exist_ok=False)
    c, pins = source_curves(source_pdf, related_pdf)
    metrics = []
    failure = failure_receipt(model, rk4)
    for label, aspect in [("square_reference", 1.0), ("prototype_aspect_hypothesis", 23 / 18.5)]:
        for row in c:
            n, x0, y0, t0, tol0, x1, y1, t1, tol1 = row
            m = network(n, aspect, model, rk4)
            if not (m["native_ref_max_K"] < 1e-9 and m["heat_balance_W"] < 1e-7):
                raise ValueError(f"Native relaxation failed: {n=}, {aspect=}")
            m.update(
                shape=label,
                role="calibration" if n == 1 else "withheld_grid",
                mejuto_figure_K=t0,
                mejuto_conditional_raster_tol_K=tol0,
                boglietti_figure_K=t1,
                boglietti_conditional_raster_tol_K=tol1,
                mejuto_difference_K=m["native_mean_K"] - t0,
                boglietti_difference_K=m["native_mean_K"] - t1,
            )
            metrics.append(m)
    with (o / "grid-comparison.csv").open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=metrics[0].keys())
        w.writeheader()
        w.writerows(metrics)
    with (o / "source-readback.csv").open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(
            [
                "n",
                "mejuto_x",
                "mejuto_y",
                "mejuto_K",
                "mejuto_tol_K",
                "boglietti_x",
                "boglietti_y",
                "boglietti_K",
                "boglietti_tol_K",
            ]
        )
        w.writerows(c)
    tr, table = table_audit(source_table(related_pdf))
    with (o / "table5-3-comparison.csv").open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(
            [
                "row",
                "source_Pcu_W",
                "source_Pfe_W",
                "source_1x1_K",
                "source_10x10_K",
                "two_input_1x1_K",
                "two_input_10x10_K",
                "factor_point88_K",
                "source_ratio",
                "role",
            ]
        )
        w.writerows(tr)
    agg = {}
    for name in ["square_reference", "prototype_aspect_hypothesis"]:
        v = [m for m in metrics if m["shape"] == name and m["n"] > 1]
        agg[name] = {
            k: float(max(abs(m[k]) for m in v))
            for k in ["mejuto_difference_K", "boglietti_difference_K"]
        }
        agg[name]["mejuto_matches_conditional_raster"] = sum(
            abs(m["mejuto_difference_K"]) <= m["mejuto_conditional_raster_tol_K"] for m in v
        )
        agg[name]["boglietti_matches_conditional_raster"] = sum(
            abs(m["boglietti_difference_K"]) <= m["boglietti_conditional_raster_tol_K"] for m in v
        )
        m = next(x for x in v if x["n"] == 10)
        agg[name]["mejuto_exact_10x10_mean_gap_K"] = m["native_mean_K"] - 17.71
        agg[name]["mejuto_exact_FEA_mean_gap_K"] = m["native_mean_K"] - 17.07
        agg[name]["boglietti_exact_10x10_peak_gap_K"] = m["native_peak_K"] - 35.8
    result = dict(
        boglietti_sha256=B_SHA,
        mejuto_sha256=M_SHA,
        raster_receipts=pins,
        native_sha256=sha(REPO / "src/oeal/multiphysics.py"),
        compiler_sha256=sha(REPO / "src/oeal/algorithm_model.py"),
        transcription_sha256=sha(REPO / "examples/paper/classic_boglietti.md"),
        source_loss_W=P,
        source_ambient_C=0,
        calibration_1x1_K=T1,
        pinned_sources=PINS,
        source_FEA_mean_K=17.07,
        source_Mejuto_10x10_mean_K=17.71,
        source_Boglietti_peak_K=35.8,
        native_cases=len(metrics),
        native_relaxation_steps=sum(m["steps"] for m in metrics),
        native_ref_max_K=max(m["native_ref_max_K"] for m in metrics),
        heat_balance_W=max(m["heat_balance_W"] for m in metrics),
        withheld_figure_comparison=agg,
        table5_3=table,
        scientific_acceptance="not_evaluated",
        hardware_acceptance="not_evaluated",
    )
    (o / "summary.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    write_json(o / "failure-retained.json", failure)
    write_json(o / "provenance.json", provenance(o))
    verify_output(source_pdf, related_pdf, o)
    return result


def write_json(path, data):
    path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")


def provenance(output_dir):
    names = [*SEALED_OUTPUTS, "failure-retained.json"]
    hashes = {name: sha(output_dir / name) for name in names}
    return dict(
        source_pdf_sha256=B_SHA,
        related_pdf_sha256=M_SHA,
        pinned_sources=PINS,
        benchmark_sha256=sha(Path(__file__)),
        prior_archive_sha256=SEALED_ARCHIVE_SHA,
        retained_failure_sha256=FAILURE_SHA,
        verification_policy="strict_historical_identity",
        output_sha256=hashes,
        prior_sealed_byte_matches={k: hashes[k] == v for k, v in SEALED_OUTPUTS.items()},
        scientific_acceptance="not_evaluated",
        hardware_acceptance="not_evaluated",
    )


def verify_output(source_pdf, related_pdf, output_dir):
    # No receipt supplied by the output directory is an independent trust anchor.
    # Historical file identities are fixed; any differing replay requires a new,
    # independently reviewed benchmark/receipt, not self-sealing this archive.
    verify_inputs(source_pdf, related_pdf)
    expected = {*SEALED_OUTPUTS, "failure-retained.json", "provenance.json"}
    if (
        output_dir.is_symlink()
        or {p.name for p in output_dir.iterdir()} != expected
        or any(not p.is_file() or p.is_symlink() for p in output_dir.iterdir())
    ):
        raise ValueError("Missing or unexpected benchmark output")
    receipt = json.loads((output_dir / "provenance.json").read_text())
    if receipt != provenance(output_dir):
        raise ValueError("Benchmark output digest or provenance mismatch")
    for name, expected_sha in SEALED_OUTPUTS.items():
        if sha(output_dir / name) != expected_sha:
            raise ValueError(f"Historical sealed output digest mismatch: {name}")
    result = json.loads((output_dir / "summary.json").read_text())
    failure = json.loads((output_dir / "failure-retained.json").read_text())
    with (output_dir / "grid-comparison.csv").open(newline="", encoding="utf-8") as f:
        grid = list(csv.DictReader(f))
    with (output_dir / "source-readback.csv").open(newline="", encoding="utf-8") as f:
        curves = list(csv.DictReader(f))
    with (output_dir / "table5-3-comparison.csv").open(newline="", encoding="utf-8") as f:
        table = list(csv.DictReader(f))
    if (
        (result["scientific_acceptance"], result["hardware_acceptance"])
        != (
            "not_evaluated",
            "not_evaluated",
        )
        or result["boglietti_sha256"] != B_SHA
        or result["mejuto_sha256"] != M_SHA
        or result["pinned_sources"] != PINS
        or result["source_loss_W"] != P
        or result["calibration_1x1_K"] != T1
    ):
        raise ValueError("Source or scientific scope mismatch")
    model, rk4 = native_bindings()
    if (
        failure != failure_receipt(model, rk4)
        or sha(output_dir / "failure-retained.json") != FAILURE_SHA
    ):
        raise ValueError("Retained failure receipt differs from native and scalar oracle")
    source_columns = ("source_Pcu_W", "source_Pfe_W", "source_1x1_K", "source_10x10_K")
    source_values = np.array([[float(r[k]) for k in source_columns] for r in table])
    if not np.array_equal(source_values, source_table(related_pdf)):
        raise ValueError("Table 5.3 values differ from exact related PDF")
    held = [r for r in grid if r["role"] == "withheld_grid"]
    if (len(grid), len(held), len(curves), len(table), result["native_cases"]) != (
        22,
        20,
        11,
        10,
        22,
    ):
        raise ValueError("Source comparison coverage mismatch")
    if sum(int(r["steps"]) for r in grid) != result["native_relaxation_steps"]:
        raise ValueError("Native step count mismatch")
    if [int(r["n"]) for r in curves] != list(range(1, 12)):
        raise ValueError("Source grid order mismatch")
    cases = [
        (label, n)
        for label in ("square_reference", "prototype_aspect_hypothesis")
        for n in range(1, 12)
    ]
    for r, (shape, n) in zip(grid, cases, strict=True):
        role = "calibration" if n == 1 else "withheld_grid"
        if (r["shape"], int(r["n"]), r["role"]) != (shape, n, role) or not (
            0 <= float(r["native_ref_max_K"]) < 1e-9 and 0 <= float(r["heat_balance_W"]) < 1e-7
        ):
            raise ValueError("Native case order or numerical tolerance mismatch")
        curve = curves[n - 1]
        for label in ("mejuto", "boglietti"):
            if (float(r[f"{label}_figure_K"]), float(r[f"{label}_conditional_raster_tol_K"])) != (
                float(curve[f"{label}_K"]),
                float(curve[f"{label}_tol_K"]),
            ):
                raise ValueError("Source curve readback mismatch")
    for shape in ("square_reference", "prototype_aspect_hypothesis"):
        expected = [r for r in held if r["shape"] == shape]
        for label in ("mejuto", "boglietti"):
            matches = sum(
                abs(float(r[f"{label}_difference_K"]))
                <= float(r[f"{label}_conditional_raster_tol_K"])
                for r in expected
            )
            if (
                matches
                != result["withheld_figure_comparison"][shape][
                    f"{label}_matches_conditional_raster"
                ]
                or matches != 10
            ):
                raise ValueError("Conditional figure match count mismatch")
    for r in held:
        for label in ("mejuto", "boglietti"):
            delta = float(r["native_mean_K"]) - float(r[f"{label}_figure_K"])
            if not (
                abs(delta - float(r[f"{label}_difference_K"])) < 1e-10
                and abs(delta) <= float(r[f"{label}_conditional_raster_tol_K"])
            ):
                raise ValueError("Held-out conditional figure comparison mismatch")
    if [r["role"] for r in table] != [
        "calibration" if i in (2, 3) else "holdout" for i in range(10)
    ]:
        raise ValueError("Two-row calibration split mismatch")
    for column in ("1x1", "10x10"):
        index = 0 if column == "1x1" else 1
        max_error = max(
            abs(float(r[f"two_input_{column}_K"]) - float(r[f"source_{column}_K"]))
            for r in table
            if r["role"] == "holdout"
        )
        if abs(max_error - result["table5_3"]["holdout_max_abs_error_K"][index]) > 1e-10:
            raise ValueError("Table 5.3 holdout summary mismatch")
    return receipt


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-pdf", type=Path, required=True)
    parser.add_argument("--related-pdf", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--verify-only", action="store_true")
    args = parser.parse_args(argv)
    verify_inputs(args.source_pdf, args.related_pdf)
    if args.verify_only:
        value = verify_output(args.source_pdf, args.related_pdf, args.output_dir)
    else:
        value = run(args.source_pdf, args.related_pdf, args.output_dir)
    print(json.dumps(value, indent=2))


if __name__ == "__main__":
    main()

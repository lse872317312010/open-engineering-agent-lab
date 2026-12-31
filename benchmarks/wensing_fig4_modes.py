"""Wensing Fig.4 author-proof vector mode comparison; no raw curves or hardware."""

import argparse
import hashlib
import json
import math
import os
import secrets
import stat
from pathlib import Path

import numpy as np

from benchmarks.classic_paper_components import load, wensing_features, wensing_frequencies
from benchmarks.qu_source_feedforward import _same_parent, output_directory

ROOT = Path(__file__).resolve().parents[1]
DOI = "10.1109/TRO.2016.2640183"
PDF_SHA = "839c9d00d293c638494e612e9e4e88d4c704a636a171a0804f59be575ebdf3f4"
PDF_BYTES = 4871537
MB, ML, INERTIA, R, KI = 32.0, 3.0, 0.01, 0.1, 1e6
SAMPLES = tuple(10 ** (1 + k / 2) for k in range(9))
MARGINS = (0.5, 1.0)
PINS = {
    "benchmarks/classic_paper_components.py": (
        "a5cd8b637eccf37aba84153a74f0935a707f84413219dcc3807fe430ae2199aa"
    ),
    "benchmarks/qu_source_feedforward.py": (
        "e54dd452146c21cf77391500a41438ceff096d27b6c843752ce54e33d6501d3f"
    ),
    "examples/paper/classic_wensing.json": (
        "1b061ec36bddd9466c3b07f4a06e56d83b8d03afd90427dce3ef4fbd118cf160"
    ),
    "examples/paper/classic_wensing.md": (
        "b735dfff64c112323e7531914f79ee33a5abaa0d78c14e62117494ee63d2e041"
    ),
    "src/oeal/algorithm_model.py": (
        "4b626f9d96cc4f3763f6da2e11defc82e1c9fd8143d8a8885c1410b8c85d5984"
    ),
    "src/oeal/paper_source.py": (
        "811d0f1593726687daa9f559574795ba95f64f44ab8a6fd6c6318df3b4c4b078"
    ),
}
PATHS = {
    "lower_mode": (230, (0.0, 0.0, 1.0), False),
    "upper_mode": (231, (1.0, 0.0, 0.0), False),
    "rigid": (232, (0.0, 0.0, 0.0), True),
    "upper_asymptote": (233, (1.0, 0.0, 0.0), True),
    "lower_asymptote": (234, (0.0, 0.0, 1.0), True),
}


def require(test, msg):
    if not test:
        raise ValueError(msg)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def read_source(path):
    import fitz

    p = Path(path).absolute()
    require(
        p.resolve() == p and p.is_file() and p.stat().st_size == PDF_BYTES,
        "exact canonical PDF required",
    )
    raw = p.read_bytes()
    require(digest(raw) == PDF_SHA, "source identity differs")
    with fitz.open(stream=raw, filetype="pdf") as doc:
        require(
            len(doc) == 14 and tuple(doc[3].rect) == (0.0, 0.0, 612.0, 792.0),
            "source edition differs",
        )
        page = doc[3]
        require(
            "Series Spring Constant" in page.get_text() and "Frequency (Hz)" in page.get_text(),
            "source axis labels differ",
        )
        ds = page.get_drawings()
        spans = [
            span
            for block in page.get_text("dict")["blocks"]
            for line in block.get("lines", [])
            for span in line["spans"]
            if 378 <= span["bbox"][0] <= 386 and 75 <= span["bbox"][1] <= 94
        ]
        # PDF's embedded font extracts omega as "!". Tie each label to its legend y.
        labels = []
        for index in (239, 240):
            center = ds[index]["rect"].y0
            tokens = [
                span["text"] for span in spans if span["bbox"][1] <= center <= span["bbox"][3]
            ]
            labels.append("".join(tokens))
        require(labels == ["~!1", "~!2"], "dashed legend text identity differs")
    require(len(ds) == 263, "drawing inventory differs")
    x = [ds[k]["rect"].x0 for k in range(162, 171, 2)]
    y = [ds[k]["rect"].y0 for k in range(222, 229, 2)]
    dx, dy = (x[-1] - x[0]) / 4, (y[0] - y[-1]) / 3
    require(42 < dx < 43 and 36 < dy < 37, "log calibration differs")
    err = max(abs(a - (x[0] + j * dx)) for j, a in enumerate(x))
    err = max(err, max(abs(a - (y[0] - j * dy)) for j, a in enumerate(y)))
    require(err < 0.001, "tick residual differs")
    # Identify each legend corresponding line independently, same stroke/dash/color.
    lines = {}
    for j, (label, (idx, color, dashed)) in enumerate(PATHS.items()):
        d, legend = ds[idx], ds[236 + j]
        require(
            d["color"] == legend["color"] == color
            and d["dashes"] == legend["dashes"]
            and (d["dashes"] != "[] 0") == dashed
            and d["width"] == legend["width"]
            and len(d["items"]) == 19
            and len(legend["items"]) == 1,
            "source curve or legend identity differs",
        )
        require(all(a[0] == "l" for a in d["items"]), "nonlinear source stroke")
        pts = [(float(d["items"][0][1].x), float(d["items"][0][1].y))]
        for _, a, b in d["items"]:
            require(pts[-1] == (a.x, a.y) and b.x > a.x, "broken or reversed curve")
            pts.append((float(b.x), float(b.y)))
        require(
            abs(pts[0][0] - x[0]) < 0.001 and abs(pts[-1][0] - x[-1]) < 0.001,
            "source line domain differs",
        )
        lines[label] = (np.array(pts), d["width"] / 2)
    return x, y, dx, dy, err, lines, fitz.VersionBind


def source_at(points, stroke, x, y0, dy, margin):
    # Geometry envelope: dashed centerline describes its geometric path even
    # where dash gap or overlay hides ink. Do not infer raw author samples.
    xx, yy = points.T
    a, b = max(xx[0], x - margin), min(xx[-1], x + margin)
    require(a <= x <= b, "outside visible curve domain")
    interior = [float(v) for v in xx if a < v < b]
    values = [float(np.interp(v, xx, yy)) for v in [a, *interior, b]]

    def hz(val):
        return 10 ** ((y0 - val) / dy)

    return [hz(max(values) + margin + stroke), hz(min(values) - margin - stroke)]


def arithmetic(ks, model):
    outputs = model.step(wensing_features(MB, ML, INERTIA, R, KI, ks), {})["outputs"]
    lo, hi = wensing_frequencies(outputs)
    rigid = math.sqrt(outputs["rigid_freq_sq"]) / math.tau
    # Independent physical coordinates q=[yb,theta,theta_m]; not scalar polynomial.
    h = np.array([[MB + ML, R * ML, 0], [R * ML, R * R * ML, 0], [0, 0, INERTIA]])
    j = np.array([1.0, R, 0.0])
    a = np.array([0.0, -1.0, 1.0])
    k = KI * np.outer(j, j) + ks * np.outer(a, a)
    h_chol_inv = np.linalg.inv(np.linalg.cholesky(h))
    vals = np.linalg.eigvalsh(h_chol_inv @ k @ h_chol_inv.T)
    require(
        abs(vals[0]) < 1e-6 and vals[1] > 0 and vals[2] > vals[1],
        "unphysical generalized eigenvalues",
    )
    modes = np.sqrt(vals[1:]) / math.tau
    h0 = h[:2, :2].copy()
    h0[1, 1] += INERTIA
    rigid_ind = math.sqrt(KI * float(j[:2] @ np.linalg.solve(h0, j[:2]))) / math.tau
    # Eq21/Eq22 asymptotic estimates from the source, not additional exact modes.
    low_approx = math.sqrt(ks / (INERTIA * R**2 * MB / (INERTIA + R**2 * MB))) / math.tau
    high_approx = (
        math.sqrt(ks / (INERTIA * R**2 * MB * ML / (R**2 * MB * ML + INERTIA * (ML + MB))))
        / math.tau
    )
    err = max(abs(lo - modes[0]), abs(hi - modes[1]), abs(rigid - rigid_ind))
    require(err < 1e-8, "native generalized modal comparison differs")
    return dict(
        lower_mode=lo,
        upper_mode=hi,
        rigid=rigid,
        lower_asymptote=low_approx,
        upper_asymptote=high_approx,
    ), float(err)


def run(pdf):
    for f, d in PINS.items():
        require(digest((ROOT / f).read_bytes()) == d, "reviewed dependency differs")
    x, y, dx, dy, tick_err, lines, fitz_version = read_source(pdf)
    model = load("wensing")
    rows = []
    maxerr = 0.0
    for ks in SAMPLES:
        vals, err = arithmetic(ks, model)
        maxerr = max(maxerr, err)
        xx = x[0] + (math.log10(ks) - 1) * dx
        xx = max(x[0], min(x[-1], xx))
        for key, (pts, stroke) in lines.items():
            center = 10 ** ((y[0] - float(np.interp(xx, *pts.T))) / dy)
            bounds = [source_at(pts, stroke, xx, y[0], dy, m) for m in MARGINS]
            pred = vals[key]
            inside = [a <= pred <= b for a, b in bounds]
            rows.append(
                dict(
                    ks_Nm_per_rad=ks,
                    series=key,
                    source_center_Hz=center,
                    source_display_intervals_Hz=bounds,
                    comparison_Hz=pred,
                    relative_difference=pred / center - 1,
                    within_display_intervals=inside,
                    unconverted_rad_s_within=[a <= pred * math.tau <= b for a, b in bounds],
                )
            )
    counts = {}
    for key in PATHS:
        group = [r for r in rows if r["series"] == key]
        counts[key] = {
            "within_display_intervals": [
                sum(r["within_display_intervals"][i] for r in group) for i in range(2)
            ],
            "wrong_rad_s_within": [
                sum(r["unconverted_rad_s_within"][i] for r in group) for i in range(2)
            ],
            "max_abs_relative_difference": max(abs(r["relative_difference"]) for r in group),
        }
    rigid = rows[2]["comparison_Hz"]
    return dict(
        doi=DOI,
        source_pdf_sha256=PDF_SHA,
        runner_sha256=digest(Path(__file__).read_bytes()),
        code_dependencies=PINS,
        runtime={"numpy": np.__version__, "pymupdf": fitz_version},
        parameters={"mb_kg": MB, "ml_kg": ML, "I_kg_m2": INERTIA, "r_m": R, "ki_N_m": KI},
        samples_ks_Nm_per_rad=list(SAMPLES),
        margin_pt=list(MARGINS),
        source_log_axis_max_tick_residual_pt=tick_err,
        source_page=4,
        dashed_legend_text={"red": "omega_tilde_1", "blue": "omega_tilde_2"},
        dashed_geometry_equation={"red": "upper_Eq22", "blue": "lower_Eq21"},
        dashed_legend_equation_disagreement=True,
        native_static_model_evaluations=len(SAMPLES),
        source_aggregate_comparisons=len(rows),
        independent_mode_parity_max_Hz=maxerr,
        summary=counts,
        comparisons=rows,
        rigid_printed_Hz=79.7,
        rigid_native_Hz=rigid,
        rigid_printed_abs_difference_Hz=abs(rigid - 79.7),
        historical_strict_point1_Hz_gate="not_passed",
        source_figure_has_sample_clock=False,
        original_scientific_acceptance=False,
        hardware_acceptance=False,
        scope="Author-proof page 4 Fig4 plotted geometric vector paths, not raw author samples. "
        "Log-log decades and half-decades fixed; +/-0.5 and 1 point x/y display sensitivity "
        "plus half stroke width, clipped x domain. Dashed geometry includes gaps and possible "
        "annotation occlusion. Independent generalized eigenvalues vs existing static model; "
        "Eq21/22 asymptotes distinct. Dashed labels red tilde omega1 and blue tilde omega2 "
        "differ from geometric/equation annotation association red upper Eq22 and blue lower "
        "Eq21; comparator follows equation/geometry, no author error inferred. "
        "Hz axes require rad/s divided by 2pi. Source parameters "
        "roughly approximate hardware; 79.7 text discrepancy preserved, no author error "
        "adjudication, causal time response, physical simulation or hardware verification.",
        execution_trust_scope="Trusted interpreter, exact source/core, no concurrent mutation.",
    )


def publish(pdf, output, verify_only=False):
    source = Path(pdf).absolute()
    require(source.resolve() == source and source.is_file(), "canonical source required")
    with output_directory(output) as (p, fd):
        require(not p.is_relative_to(source.parent), "output must be outside source directory")
        try:
            existing = os.stat(p.name, dir_fd=fd, follow_symlinks=False)
        except FileNotFoundError:
            existing = None
        if verify_only:
            require(
                existing is not None
                and stat.S_ISREG(existing.st_mode)
                and existing.st_size <= 1024 * 1024,
                "bounded existing regular result required",
            )
        elif existing is not None:
            raise FileExistsError("output already exists")
        raw = (json.dumps(run(source), sort_keys=True, indent=2, allow_nan=False) + "\n").encode()
        _same_parent(p, fd)
        if verify_only:
            readfd = os.open(p.name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=fd)
            with os.fdopen(readfd, "rb") as stream:
                actual = os.fstat(stream.fileno())
                require(
                    stat.S_ISREG(actual.st_mode)
                    and actual.st_size == len(raw)
                    and (actual.st_ino, actual.st_dev) == (existing.st_ino, existing.st_dev)
                    and stream.read(len(raw) + 1) == raw,
                    "result differs",
                )
            _same_parent(p, fd)
            return
        tmp = ".wensing-fig4-stage-" + secrets.token_hex(16)
        stage = os.open(tmp, os.O_CREAT | os.O_EXCL | os.O_WRONLY | os.O_NOFOLLOW, 0o600, dir_fd=fd)
        try:
            with os.fdopen(stage, "wb") as stream:
                require(stream.write(raw) == len(raw), "short write")
                stream.flush()
                os.fsync(stream.fileno())
            _same_parent(p, fd)
            os.link(tmp, p.name, src_dir_fd=fd, dst_dir_fd=fd, follow_symlinks=False)
        finally:
            os.unlink(tmp, dir_fd=fd)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--pdf", required=True, type=Path)
    p.add_argument("--output", required=True, type=Path)
    p.add_argument("--verify-only", action="store_true")
    a = p.parse_args()
    publish(a.pdf, a.output, a.verify_only)


if __name__ == "__main__":
    main()

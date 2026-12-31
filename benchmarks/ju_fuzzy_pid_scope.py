"""Ju Table1/Eq22 and Figs8–10 source-scoped benchmark."""

import argparse
import hashlib
import json
import math
import os
import secrets
import stat
import subprocess
import tempfile
from dataclasses import replace
from pathlib import Path

import numpy as np

from benchmarks import frontier_ju_flexible_joint as prior
from benchmarks.qu_source_feedforward import _same_parent, output_directory
from benchmarks.track_e.joint import ideal_joint
from oeal.algorithm_model import compile_model
from oeal.multiphysics import joint_rhs, rk4

ROOT = Path(__file__).resolve().parents[1]
DOI = prior.DOI
SHA = prior.PDF_SHA
PINS = {
    "benchmarks/qu_source_feedforward.py": (
        "e54dd452146c21cf77391500a41438ceff096d27b6c843752ce54e33d6501d3f"
    ),
    "benchmarks/frontier_qu_double_position.py": (
        "f5d2995dd5b9b3b5ddc3bcdfc32d18fefea69aa83a62ffd43e4429d413b79917"
    ),
    "benchmarks/frontier_ju_flexible_joint.py": (
        "a8f646c0f4da5e17336cbb854bcbb00ffb7715ad49b472b25082f9806ff9825d"
    ),
    "benchmarks/track_e/joint.py": (
        "f98752260efc878b76cf4d48e84109dae4a3db4aa1e41c87cf1245d42e43d2d0"
    ),
    "src/oeal/algorithm_model.py": (
        "4b626f9d96cc4f3763f6da2e11defc82e1c9fd8143d8a8885c1410b8c85d5984"
    ),
    "src/oeal/paper_source.py": (
        "811d0f1593726687daa9f559574795ba95f64f44ab8a6fd6c6318df3b4c4b078"
    ),
    "src/oeal/multiphysics.py": (
        "093bd7a0374a262343661903f5908a4833d64a8906ba0d7c24ae35df684cbcae"
    ),
    "src/oeal/models/__init__.py": (
        "e2b59295bde93e12b922876d581058f3fa578d72234d1a7ee72aa74938fbe57d"
    ),
    "src/oeal/models/pmsm.py": ("494ca5dd0bfeb062340ed3f2d67f814ad6afdd3f65e3fa44fcf35eb05e0e404f"),
    "src/oeal/studies.py": ("c0c80073b5129969ac97cd3183b1d0db48ccac006130e5cc3c24a4951c194414"),
}
# Page9: rate rows, error columns; P,I,D center + 3, NB=0, PB=6.
TABLE = (
    "604 602 510 510 420 331 334",
    "604 602 510 421 421 332 233",
    "503 512 521 421 332 242 243",
    "513 512 422 332 242 152 153",
    "413 423 333 243 243 153 163",
    "436 332 244 144 154 164 066",
    "336 335 145 155 154 064 066",
)
RULES = np.array([[[int(c) - 3 for c in t] for t in row.split()] for row in TABLE])
TEXT = (
    "Ju p9 Table1, error rate rows, error columns; centers -3..3; "
    "p10 Eq22 mean over 49 rule centers weighted by heights. "
    "Transcription indices: " + ";".join(TABLE)
)
TARGET = math.radians(2000)
DT = 0.005


def sha(data):
    return hashlib.sha256(data).hexdigest()


def gate(pdf):
    prior.guard(pdf)
    for name, digest in PINS.items():
        p = ROOT / name
        if p.resolve() != p or not p.is_file() or sha(p.read_bytes()) != digest:
            raise ValueError("wrong core pin: " + name)


def compiler():
    h = sha(TEXT.encode())
    source = dict(
        schema="oeal.paper-source/1",
        citation=DOI,
        source_kind="transcription",
        source_sha256=h,
        extractor="utf8",
        pages=[dict(page=1, text=TEXT, sha256=h)],
    )
    anchor = dict(page=1, start=0, end=len(TEXT), sha256=h)
    eq = []

    def add(name, expr):
        eq.append(dict(name=name, expr=expr, unit="1", anchor=anchor))

    for i in range(7):
        add(f"z{i}", "+".join(f"w{i}{j}" for j in range(7)))
        for k in range(3):
            add(f"y{k}{i}", "+".join(f"({int(RULES[i, j, k])})*w{i}{j}" for j in range(7)))
    add("den", "+".join(f"z{i}" for i in range(7)))
    for k in range(3):
        add(f"out{k}", "(" + "+".join(f"y{k}{i}" for i in range(7)) + ")/den")
    return compile_model(
        dict(
            schema="oeal.algorithm-spec/1",
            id="ju-table1-center",
            period_s=DT,
            source_sha256=h,
            assumptions=[
                "External min membership heights, Eq22 49-rule weighted centers.",
                "5ms conditional, actual controller clock unspecified.",
            ],
            inputs=dict.fromkeys([f"w{i}{j}" for i in range(7) for j in range(7)], "1"),
            parameters={},
            states={},
            equations=eq,
            outputs={f"out{k}": f"out{k}" for k in range(3)},
            updates={},
        ),
        source,
    )


def membership(x, sigma):
    if not -3 <= x <= 3 or sigma <= 0:
        raise ValueError("normalized membership domain")
    return np.array(
        [
            math.exp(-0.5 * ((x - c) / sigma) ** 2) if abs(c) == 3 else max(0.0, 1 - abs(x - c))
            for c in range(-3, 4)
        ]
    )


def weighted(comp, e, rate, sigma, transpose=False):
    w = np.minimum(membership(rate, sigma)[:, None], membership(e, sigma)[None, :])
    if transpose:
        w = w.T
    got = comp.step({f"w{i}{j}": float(w[i, j]) for i in range(7) for j in range(7)})["outputs"]
    return np.array([got[f"out{k}"] for k in range(3)]), w


def rules_audit(comp):
    max_error = max_center = max_overlap = max_transpose = max_sigma = 0.0
    for i in range(7):
        for j in range(7):
            weights = {f"w{m}{n}": float((m, n) == (i, j)) for m in range(7) for n in range(7)}
            out = comp.step(weights)["outputs"]
            max_center = max(
                max_center, max(abs(out[f"out{k}"] - RULES[i, j, k]) for k in range(3))
            )
    for e in np.linspace(-3, 3, 13):
        for r in np.linspace(-3, 3, 13):
            got, w = weighted(comp, e, r, 0.425)
            ref = np.array(
                [
                    math.fsum(
                        float(w[i, j]) * int(RULES[i, j, k]) for i in range(7) for j in range(7)
                    )
                    / math.fsum(w.ravel())
                    for k in range(3)
                ]
            )
            max_error = max(max_error, float(np.max(abs(got - ref))))
            grouped = []
            for k in range(3):
                h = np.array(
                    [
                        max(
                            [
                                float(w[i, j])
                                for i in range(7)
                                for j in range(7)
                                if RULES[i, j, k] == c
                            ],
                            default=0.0,
                        )
                        for c in range(-3, 4)
                    ]
                )
                grouped.append(np.dot(h, np.arange(-3, 4)) / sum(h))
            max_overlap = max(max_overlap, float(np.max(abs(got - grouped))))
            trans, _ = weighted(comp, e, r, 0.425, True)
            alt, _ = weighted(comp, e, r, 0.5)
            max_transpose = max(max_transpose, float(np.max(abs(got - trans))))
            max_sigma = max(max_sigma, float(np.max(abs(got - alt))))
    return dict(
        center_cases=49,
        center_error=max_center,
        overlap_cases=169,
        independent_error=max_error,
        grouped_max_difference=max_overlap,
        transposed_difference=max_transpose,
        sigma_difference=max_sigma,
    )


# label,page,color,crop x/y, calibrated time and speed axes, band, event.
DISPLAY_SPECS = [
    (
        "8b_fuzzy",
        10,
        "red",
        823,
        1293,
        1190,
        1508,
        821,
        1295,
        0,
        3,
        1354,
        1210,
        2000,
        4000,
        100,
        0,
    ),
    (
        "8b_fixed",
        10,
        "blue",
        823,
        1293,
        1190,
        1508,
        821,
        1295,
        0,
        3,
        1354,
        1210,
        2000,
        4000,
        100,
        0,
    ),
    ("9a_fuzzy", 11, "red", 294, 741, 925, 1260, 293, 742, 2, 4, 1240, 975, 2000, 2400, 40, 2),
    (
        "9a_fixed",
        11,
        "black",
        294,
        741,
        925,
        1260,
        293,
        742,
        2,
        4,
        1240,
        975,
        2000,
        2400,
        40,
        2,
    ),
    (
        "9b_fuzzy",
        11,
        "red",
        827,
        1058,
        927,
        1302,
        826,
        1295,
        2,
        6,
        1079,
        963,
        2000,
        2040,
        10,
        2,
    ),
    (
        "9b_fixed",
        11,
        "black",
        827,
        1058,
        927,
        1302,
        826,
        1295,
        2,
        6,
        1079,
        963,
        2000,
        2040,
        10,
        2,
    ),
    ("10_fuzzy", 12, "red", 306, 1235, 440, 668, 304, 1237, 0, 10, 471, 647, 2000, 0, 100, 0),
]


def display(pdf):
    """Aggregate visible ink, never recover hidden samples or emit raw graph."""
    from PIL import Image

    out = []
    with tempfile.TemporaryDirectory() as tmp:
        prefix = str(Path(tmp) / "p")
        subprocess.run(
            ["pdftoppm", "-f", "10", "-l", "12", "-r", "180", "-png", str(pdf), prefix],
            check=True,
            capture_output=True,
            timeout=30,
        )
        for (
            name,
            p,
            c,
            x0,
            x1,
            y0,
            y1,
            xa,
            xb,
            ta,
            tb,
            ya,
            yb,
            va,
            vb,
            band,
            event,
        ) in DISPLAY_SPECS:
            arr = np.array(Image.open(f"{prefix}-{p:02}.png").convert("RGB"), dtype=int)
            if arr.shape != (2105, 1489, 3):
                raise ValueError("source raster geometry changed")
            patch = arr[y0 : y1 + 1, x0 : x1 + 1]
            r, g, b = patch[:, :, 0], patch[:, :, 1], patch[:, :, 2]
            if c == "red":
                mask = (r > g + 45) & (r > b + 45)
            elif c == "blue":
                mask = (b > r + 45) & (b > g + 45)
            else:
                mask = (np.maximum(np.maximum(r, g), b) - np.minimum(np.minimum(r, g), b) < 12) & (
                    r < 75
                )
            if name.startswith("9a"):
                # Label at upper left and legend well above decaying response.
                mask[: 960 - y0, :] = False
                mask[: 1140 - y0, 350 - x0 :] = False
            if name.startswith("9b"):
                mask[: 960 - y0, :] = False  # Panel label, not signal.
            if name == "10_fuzzy":
                mask[:, 531 - x0 : 541 - x0] = False
            yy, xx = np.nonzero(mask)
            xx = xx + x0
            yy = yy + y0
            if len(xx) == 0:
                raise ValueError("missing source ink")
            sy = (vb - va) / (yb - ya)
            sx = (tb - ta) / (xb - xa)
            tol = 3 * abs(sy)
            v = va + (yy - ya) * sy
            row = dict(
                figure=name,
                band_deg_s=band,
                event_s=event,
                ink_columns=int(len(set(xx))),
                crop_columns=x1 - x0 + 1,
                visible_max_interval_deg_s=[float(max(v) - tol), float(max(v) + tol)],
                visible_min_interval_deg_s=[float(min(v) - tol), float(min(v) + tol)],
            )
            for tag, eps in (("certain", band + tol), ("possible", max(0, band - tol))):
                hits = xx[abs(v - 2000) > eps]
                row[f"last_{tag}_visible_outside_elapsed_s"] = (
                    None
                    if len(hits) == 0
                    else [
                        max(0.0, float(ta + (max(hits) - 3 - xa) * sx - event)),
                        float(ta + (max(hits) + 3 - xa) * sx - event),
                    ]
                )
            out.append(row)
    return out


def embedded_display(pdf):
    """Original embedded RGB sensitivity: same page anchors and ±3 display-pixel margin."""
    import fitz

    image_ids = {10: (520, 1351, 604), 11: (548, 1351, 567), 12: (580, 958, 468)}
    out = []
    with fitz.open(str(pdf)) as doc:
        images = {}
        for page, (xref, width, height) in image_ids.items():
            p = doc[page - 1]
            rects = p.get_image_rects(xref)
            pix = fitz.Pixmap(doc, xref)
            if len(rects) != 1 or (pix.width, pix.height, pix.n) != (width, height, 3):
                raise ValueError("original Ju embedded image geometry differs")
            rect = rects[0]
            arr = np.frombuffer(pix.samples, np.uint8).reshape(height, width, 3).astype(int)
            yy, xx = np.indices((height, width), dtype=float)
            xx = (rect.x0 + (xx + 0.5) * rect.width / width) * 2.5
            yy = (rect.y0 + (yy + 0.5) * rect.height / height) * 2.5
            images[page] = (arr, xx, yy, xref)
        for (
            name,
            p,
            c,
            x0,
            x1,
            y0,
            y1,
            xa,
            xb,
            ta,
            tb,
            ya,
            yb,
            va,
            vb,
            band,
            event,
        ) in DISPLAY_SPECS:
            arr, X, Y, xref = images[p]
            r, g, b = arr[:, :, 0], arr[:, :, 1], arr[:, :, 2]
            mask = (X >= x0) & (X <= x1) & (Y >= y0) & (Y <= y1)
            if c == "red":
                mask &= (r > g + 45) & (r > b + 45)
            elif c == "blue":
                mask &= (b > r + 45) & (b > g + 45)
            else:
                mask &= (arr.max(axis=2) - arr.min(axis=2) < 12) & (r < 75)
            if name.startswith("9a"):
                mask &= (Y >= 960) & ((X < 350) | (Y >= 1140))
            if name.startswith("9b"):
                mask &= Y >= 960
            if name == "10_fuzzy":
                mask &= (X < 531) | (X >= 541)
            xx, yy = X[mask], Y[mask]
            if len(xx) == 0:
                raise ValueError("embedded Ju source ink absent")
            sx = (tb - ta) / (xb - xa)
            sy = (vb - va) / (yb - ya)
            tol = 3 * abs(sy)
            v = va + (yy - ya) * sy
            row = dict(
                figure=name,
                xref=xref,
                visible_max_interval_deg_s=[float(max(v) - tol), float(max(v) + tol)],
                visible_min_interval_deg_s=[float(min(v) - tol), float(min(v) + tol)],
            )
            for tag, eps in (("certain", band + tol), ("possible", max(0, band - tol))):
                hits = xx[abs(v - 2000) > eps]
                row[f"last_{tag}_visible_outside_elapsed_s"] = (
                    None
                    if len(hits) == 0
                    else [
                        max(0.0, float(ta + (max(hits) - 3 - xa) * sx - event)),
                        float(ta + (max(hits) + 3 - xa) * sx - event),
                    ]
                )
            out.append(row)
    return out


def sensitivity_union(raster, embedded):
    """Hull is conservative for two selected color/coordinate methods, not sample coverage."""
    out = []
    keys = (
        "visible_max_interval_deg_s",
        "visible_min_interval_deg_s",
        "last_certain_visible_outside_elapsed_s",
        "last_possible_visible_outside_elapsed_s",
    )
    for a, b in zip(raster, embedded, strict=True):
        if a["figure"] != b["figure"]:
            raise ValueError("source panel ordering differs")
        row = dict(figure=a["figure"])
        for k in keys:
            boxes = [v for v in (a[k], b[k]) if v is not None]
            row[k] = [min(v[0] for v in boxes), max(v[1] for v in boxes)] if boxes else None
        out.append(row)
    return out


def held_transition(matrix):
    """Independent converged Taylor/squaring exponential, not a native plant integrator."""
    norm = np.linalg.norm(matrix, ord=np.inf)
    scale = max(0, math.ceil(math.log2(max(1.0, 2 * norm))))
    a = matrix / (2**scale)
    term = out = np.eye(len(a))
    for k in range(1, 41):
        term = term @ a / k
        out = out + term
        if np.linalg.norm(term, ord=np.inf) < 1e-17:
            break
    else:
        raise ValueError("independent exponential failed convergence")
    for _ in range(scale):
        out = out @ out
    return out


def conditional(comp, mode, jl, substeps):
    """Ideal linear torque plant hypothesis, not source voltage controller."""
    m, j = ideal_joint(jl, jl, prior.K)
    m = replace(m, viscous_friction_nms=0.00010)
    j = replace(j, load_viscous_nms=prior.C2)
    scale = (0.00010 + prior.C2) * TARGET
    base = np.array([1.0, 1.0, 0.05])
    increments = np.array([0.1, 0.1, 0.01])
    x = np.zeros(4)
    xr = x.copy()
    last_e = 0.0
    integ = 0.0
    peak = 0.0
    last_out = None
    max_error = 0.0
    max_angle_error = max_speed_error = 0.0
    steps = 0
    reason = None
    A = np.array(
        [
            [0, 1, 0, 0],
            [-prior.K / jl, -0.00010 / jl, prior.K / jl, 0],
            [0, 0, 0, 1],
            [prior.K / jl, 0, -prior.K / jl, -prior.C2 / jl],
        ]
    )
    aug = np.zeros((6, 6))
    aug[:4, :4] = A
    aug[1, 4] = scale / jl
    aug[3, 5] = -scale / jl
    E = held_transition(aug * DT)
    for tick in range(1200):
        e = (TARGET - x[3]) / TARGET
        rate = (e - last_e) / DT if tick else 0.0
        integ = integ + e * DT
        gain = base.copy()
        if mode != "fixed":
            v, _ = weighted(
                comp,
                float(np.clip(e * 3, -3, 3)),
                float(np.clip(rate * 0.05, -3, 3)),
                0.425,
                mode == "transpose",
            )
            gain += increments * v
        tau = scale * (gain[0] * e + gain[1] * integ + gain[2] * rate)
        if mode == "reversed":
            tau = -tau
        load = 0.1 * scale if tick >= 400 else 0.0
        xr = E[:4, :4] @ xr + E[:4, 4] * (tau / scale) + E[:4, 5] * (load / scale)
        for _ in range(substeps):
            x = rk4(
                lambda t, z, tau=tau, load=load: joint_rhs(z, m, j, tau, load),
                0.0,
                x,
                DT / substeps,
            )
            steps += 1
        max_error = max(max_error, float(np.max(abs(x - xr))))
        max_angle_error = max(max_angle_error, float(np.max(abs(x[[0, 2]] - xr[[0, 2]]))))
        max_speed_error = max(max_speed_error, float(np.max(abs(x[[1, 3]] - xr[[1, 3]]))))
        if not np.all(np.isfinite(x)) or max(abs(x[1]), abs(x[3])) > 10 * TARGET:
            reason = "nonfinite_or_speed_domain"
            break
        peak = max(peak, float(x[3]))
        if tick >= 400 and abs(x[3] - TARGET) > 0.02 * TARGET:
            last_out = (tick + 1) * DT - 2
        last_e = e
    return dict(
        mode=mode,
        inertia_kg_m2=jl,
        substeps=substeps,
        ticks=tick + 1,
        native_steps=steps,
        stop=reason,
        peak_rad_s=peak,
        last_outside_after_step_s=last_out,
        parity_max_mixed_state=max_error,
        parity_angle_rad=max_angle_error,
        parity_speed_rad_s=max_speed_error,
        right_censored=reason is None and last_out == 4.0,
    )


def report(pdf):
    gate(pdf)
    comp = compiler()
    p = prior.report(pdf)
    jl = p["conditional_inertia_roots_kg_m2"][1]
    cases = [
        conditional(comp, mode, jl, n)
        for mode in ("fixed", "fuzzy", "transpose", "reversed")
        for n in (8, 16)
    ]
    import fitz
    from PIL import __version__ as pillow_version

    poppler = subprocess.run(["pdftoppm", "-v"], capture_output=True, check=True, timeout=5)
    raster = display(pdf)
    embedded = embedded_display(pdf)
    return dict(
        runtime=dict(
            numpy=np.__version__,
            pymupdf=fitz.__version__,
            pillow=pillow_version,
            pdftoppm=poppler.stderr.decode().splitlines()[0],
        ),
        doi=DOI,
        source_sha256=SHA,
        source_size_bytes=3112839,
        dependencies=PINS,
        runner_sha256=sha(Path(__file__).read_bytes()),
        source_target_deg_s=2000,
        source_target_rad_s=TARGET,
        text_source_times_s={
            "step_fixed": 1.8,
            "step_fuzzy": 0.6,
            "noise_fixed": 1.5,
            "noise_fuzzy": 0.6,
            "hardware_fuzzy": 0.5,
        },
        source_noise_psd_height=0.4,
        source_psd_units_bandwidth_epoch_unknown=True,
        display=raster,
        embedded_display_sensitivity=embedded,
        display_method_hulls=sensitivity_union(raster, embedded),
        rules=rules_audit(comp),
        conditional_native=cases,
        source_small_root_kg_m2=p["conditional_inertia_roots_kg_m2"][0],
        prior_fig5_calibration_native_steps=5100,
        native_reference_scope="Independent held transition receives same native-issued torque; "
        "not separate controller evolution. 92256 new substeps exclude 5100 prior Fig5 steps.",
        execution_trust_scope="Trusted interpreter and pinned clean checkout; "
        "no concurrent source mutation.",
        conditional_scope="Ideal torque port, Jm=large Fig5 Jl root; no voltage/current, "
        "Coulomb, saturation or actual scale/clock/disturbance; 5ms from identification, "
        "not controller; positive target; base PID [1,1,.05], increments [.1,.1,.01], "
        "torque scale (C1+C2)*target; normalized e*3, derivative*.05, clips ±3, "
        "0.1 scale step at 2s; no noise simulation; smaller root not identifiable.",
        display_scope="180dpi rendered ink only; separate original embedded RGB sensitivity; "
        "same page anchors and ±3 display-px deterministic bounds; hull of two methods, "
        "not a complete waveform or settling criterion; Fig10 author hardware image "
        "not our hardware; Fig9b first interval only, printed PSD lacks units/bandwidth/seed.",
        original_scientific_acceptance=False,
        hardware_acceptance=False,
    )


def publish(pdf, output, *, verify_only=False):
    source = Path(pdf).absolute()
    if source.resolve() != source or not source.is_file():
        raise ValueError("canonical Ju source required")
    with output_directory(output) as (p, fd):
        if p.is_relative_to(source.parent):
            raise ValueError("output outside source-local directory required")
        try:
            existing = os.stat(p.name, dir_fd=fd, follow_symlinks=False)
        except FileNotFoundError:
            existing = None
        if verify_only:
            if (
                existing is None
                or not stat.S_ISREG(existing.st_mode)
                or existing.st_size > 1024 * 1024
            ):
                raise ValueError("verify-only needs bounded regular existing result")
        elif existing is not None:
            raise FileExistsError("output already exists")
        raw = (
            json.dumps(report(source), sort_keys=True, indent=2, allow_nan=False) + "\n"
        ).encode()
        _same_parent(p, fd)
        if verify_only:
            readfd = os.open(p.name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=fd)
            with os.fdopen(readfd, "rb") as stream:
                actual = os.fstat(stream.fileno())
                if (
                    not stat.S_ISREG(actual.st_mode)
                    or actual.st_size != len(raw)
                    or (actual.st_dev, actual.st_ino) != (existing.st_dev, existing.st_ino)
                    or stream.read(len(raw) + 1) != raw
                ):
                    raise ValueError("existing Ju result differs from replay")
            _same_parent(p, fd)
            return
        tmp = ".ju-stage-" + secrets.token_hex(16)
        stage = os.open(tmp, os.O_CREAT | os.O_EXCL | os.O_WRONLY | os.O_NOFOLLOW, 0o600, dir_fd=fd)
        try:
            with os.fdopen(stage, "wb") as stream:
                if stream.write(raw) != len(raw):
                    raise OSError("short Ju result write")
                stream.flush()
                os.fsync(stream.fileno())
            _same_parent(p, fd)
            os.link(tmp, p.name, src_dir_fd=fd, dst_dir_fd=fd, follow_symlinks=False)
        finally:
            os.unlink(tmp, dir_fd=fd)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--pdf", type=Path, required=True)
    p.add_argument("--output", type=Path, required=True)
    p.add_argument("--verify-only", action="store_true")
    a = p.parse_args()
    publish(a.pdf, a.output, verify_only=a.verify_only)


if __name__ == "__main__":
    main()

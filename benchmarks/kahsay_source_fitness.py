"""Kahsay source Tables2–4 metric selection and Fig7 repeatability display audit."""

import argparse
import hashlib
import itertools
import json
import os
import re
import tempfile
from pathlib import Path

import numpy as np

from benchmarks.track_e import kahsay

DOI = "10.3390/en18081914"
PDF_SHA = "26914bffd78daa5ec7837e430ae8458cb72184c2aea5be4de000261f25fc17a2"
PDF_BYTES = 5005851
FIG_SHA = (
    "81ac9dbe2f81386137e134337799a401fe3bd87b84378e0a48d877e6d21f2354",
    "68fa9688aaa3f493f018022b45274e5b330568ca4fae53fa632ac5aeef661d37",
)
# Independent manual table transcription, integer units 1e-4 normalized MAE.
TABLES = (
    (
        (29, 34, 182, 256),
        (31, 37, 215, 300),
        (30, 34, 194, 267),
        (52, 62, 273, 371),
        (31, 42, 305, 398),
        (65, 75, 295, 410),
        (34, 44, 291, 379),
        (56, 71, 398, 518),
        (33, 44, 282, 368),
        (65, 75, 294, 407),
    ),
    (
        (29, 45, 481, 554),
        (22, 35, 384, 439),
        (27, 42, 447, 514),
        (86, 89, 456, 572),
        (16, 19, 199, 206),
        (91, 93, 392, 500),
        (30, 30, 166, 203),
        (47, 48, 194, 245),
        (31, 32, 177, 217),
        (91, 93, 398, 507),
    ),
    (
        (80, 121, 1536, 1688),
        (69, 104, 1355, 1480),
        (76, 116, 1488, 1632),
        (134, 143, 1103, 1264),
        (45, 60, 812, 856),
        (136, 142, 955, 1092),
        (60, 68, 709, 769),
        (73, 75, 617, 660),
        (62, 70, 725, 791),
        (138, 143, 966, 1104),
    ),
)
ELAPSED = (177194, 111639, 177072, 143704, 227285, 193510, 219612, 237213, 298029, 301922)
ROOT = Path(__file__).resolve().parents[1]
NATIVE_SHA = "2ebcf83958c05c7e4c15fe1fcc2b22801066edc6e67b96d341856ac0891211a5"


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def source(path):
    p = Path(path).absolute()
    if not p.is_file() or p.resolve() != p or p.stat().st_size != PDF_BYTES:
        raise ValueError("exact unlinked Kahsay PDF required")
    raw = p.read_bytes()
    if sha(raw) != PDF_SHA:
        raise ValueError("Kahsay source PDF differs")
    return raw


def extract_tables(doc):
    texts = [doc[12].get_text(), doc[13].get_text()]
    each = (
        texts[0].split("Table 2. Error values", 1)[1],
        texts[1].split("Table 3. Error values", 1)[1].split("Table 4. Error values", 1)[0],
        texts[1].split("Table 4. Error values", 1)[1],
    )
    pattern = r"(?m)^f(\d+)\s*\n" + r"0\.(\d{4})\s*\n" * 4 + r"(\d+)\.(\d{2}) s"
    for j, t in enumerate(each):
        values = re.findall(pattern, t)
        ids = tuple(int(v[0]) for v in values)
        if ids != tuple(range(1, 11)):
            raise ValueError("Kahsay Table2–4 row identities differ")
        for i, v in enumerate(values):
            if tuple(map(int, v[1:5])) != TABLES[j][i] or int(v[5]) * 100 + int(v[6]) != ELAPSED[i]:
                raise ValueError("Kahsay PDF table or elapsed-time transcription differs")

    gains = doc[14].get_text().split("Table 5. Task parameter values", 1)[1]
    gains = gains.split("Figure 8.", 1)[0].replace("−", "-")
    found = re.findall(r"(?m)^f(5|7|9)\s*\n" + r"(-?\d+\.\d+)\s*\n" * 4, gains)
    if [int(x[0]) for x in found] != [5, 7, 9] or tuple(
        tuple(map(float, x[1:])) for x in found
    ) != (kahsay.F5, kahsay.F7, kahsay.F9):
        raise ValueError("Kahsay original Table5 gains differ")


def front(matrix, rounding=False):
    # Each printed value represents an independent half-last-digit interval.
    # Guarantee dominance iff upper candidate <= lower comparator in every
    # coordinate, strictly less in at least one. Do not impose uncertainty on
    # max across already uncertain rows differently from max interval endpoints.
    gap = 1 if rounding else 0
    return [
        i + 1
        for i, ai in enumerate(matrix)
        if not any(
            j != i
            and all(b + gap <= a for a, b in zip(ai, aj, strict=True))
            and any(b + gap < a for a, b in zip(ai, aj, strict=True))
            for j, aj in enumerate(matrix)
        )
    ]


def rank():
    if sha((ROOT / "benchmarks/track_e/kahsay.py").read_bytes()) != NATIVE_SHA:
        raise ValueError("existing Kahsay native code differs")
    if tuple(tuple(round(v * 10000) for v in a) for a in kahsay.TABLES) != tuple(
        a[6] for a in TABLES
    ):
        raise ValueError("existing native f7 source reference differs")
    if (kahsay.F5, kahsay.F7, kahsay.F9) != (
        (22.0623, 124.0488, -0.0380, -0.0019),
        (21.9292, 121.84, -0.0481, -0.0010),
        (21.2853, 121.84, -0.0394, -0.0023),
    ):
        raise ValueError("existing native Table5 gain inventory differs")
    rows = [
        dict(T2_s=t, f=i + 1, source_errors_1e4=list(a), source_elapsed_s=ELAPSED[i] / 100)
        for t, table in zip((0.285, 0.570, 0.855), TABLES, strict=True)
        for i, a in enumerate(table)
    ]
    worst = tuple(tuple(max(table[i][k] for table in TABLES) for k in range(4)) for i in range(10))
    full = tuple(tuple(v for table in TABLES for v in table[i]) for i in range(10))
    # Independent numpy interval-envelope calculation, exact integer parity.
    arr = np.asarray(TABLES, dtype=np.int64)
    if not np.array_equal(arr.max(axis=0), worst):
        raise ValueError("Kahsay max conditional source metric parity differs")
    return dict(
        source_rows=rows,
        source_worst_errors_1e4=[list(v) for v in worst],
        nominal_double_triple_front=[front(a) for a in TABLES],
        nominal_double_triple_rounding_front=[front(a, True) for a in TABLES],
        worst_case_front=front(worst),
        worst_case_rounding_front=front(worst, True),
        all_12_coordinate_front=front(full),
        all_12_coordinate_rounding_front=front(full, True),
        source_selected_candidates=[5, 7, 9],
        source_final_selected=7,
        source_gain_constants_match_existing_native=True,
        source_elapsed_repeated_across_T2=True,
        independent_max_parity=True,
    )


def boxplot(doc):
    import fitz

    results = []
    for i, xref in enumerate((396, 397)):
        pic = fitz.Pixmap(fitz.csRGB, fitz.Pixmap(doc, xref))
        if (pic.width, pic.height) != (900, 676) or sha(pic.samples) != FIG_SHA[i]:
            raise ValueError("Kahsay reviewed Fig7 original RGB differs")
        a = np.frombuffer(pic.samples, np.uint8).reshape(676, 900, 3).astype(int)
        r, g, b = a.transpose(2, 0, 1)
        # Original labeled y-grid anchors: 120@75.5,40@507 and
        # -.01@131,-.05@577. 1px each axis/trace localization guard.
        y0, y1, v0, v1 = (75.5, 507, 120, 40) if i == 0 else (131, 577, -0.01, -0.05)
        for j, label in enumerate(("kp", "ki") if i == 0 else ("k1", "k4")):
            bounds = []
            pixels = []
            for threshold in (50, 80, 120):
                mask = (r - g > threshold) & (r - b > threshold)
                y, x = np.where(mask[:, j * 450 : (j + 1) * 450])
                if len(y) < 350:
                    raise ValueError("Kahsay red stroke insufficient")
                pixels.append([int(y.min()), int(y.max())])
                vals = [
                    v0 + (yy - a0) * (v1 - v0) / (a1 - a0)
                    for a0, a1, yy in itertools.product(
                        (y0 - 1, y0 + 1), (y1 - 1, y1 + 1), (float(y.min()) - 1, float(y.max()) + 1)
                    )
                ]
                bounds.extend(vals)
            results.append(
                dict(
                    parameter=label,
                    red_threshold_y_pixel_bands=pixels,
                    source_red_stroke_value_interval=[min(bounds), max(bounds)],
                    visible_stroke_max_height_px=max(b - a + 1 for a, b in pixels),
                )
            )
    return results


def audit(path):
    import fitz

    raw = source(path)
    doc = fitz.open(stream=raw, filetype="pdf")
    if len(doc) != 24:
        raise ValueError("Kahsay source page count differs")
    extract_tables(doc)
    return dict(
        paper_doi=DOI,
        source_pdf_sha256=PDF_SHA,
        source_pages=24,
        source_Fig7_RGB_sha256=list(FIG_SHA),
        source_Fig7_boxplots=boxplot(doc),
        source_Fig7_objective="Eq17 (f3), 10 runs, source narrative",
        source_raw_optimizer_runs_recovered=0,
        source_raw_measurement_rows=0,
        source_metric="Eq25 direct-feedback model-output deviation MAE, not tracking error",
        source_elapsed_scope="offline optimizer elapsed time, not embedded WCET",
        source_plot_stroke_is_run_variance=False,
        author_optimizer_replay=False,
        full_paper_acceptance=False,
        hardware_acceptance=False,
        **rank(),
    )


def canonical(r):
    return (json.dumps(r, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()


def publish(path, raw, verify):
    p = Path(path).absolute()
    if not p.parent.is_dir() or p.parent.resolve() != p.parent or p.is_symlink():
        raise ValueError("unlinked existing output parent required")
    if verify:
        if not p.is_file() or p.stat().st_size != len(raw) or p.read_bytes() != raw:
            raise ValueError("reviewed source aggregate differs")
        return
    if p.exists():
        raise ValueError("output already exists")
    fd, name = tempfile.mkstemp(dir=p.parent, prefix=".kahsay-source-", suffix=".tmp")
    tmp = Path(name)
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(raw)
            f.flush()
            os.fsync(f.fileno())
        os.link(tmp, p)
    finally:
        tmp.unlink()


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source-pdf", required=True)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--verify-only", action="store_true")
    a = p.parse_args()
    publish(a.out, canonical(audit(a.source_pdf)), a.verify_only)


if __name__ == "__main__":
    main()

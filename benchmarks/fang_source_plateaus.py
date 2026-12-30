"""Fang source Fig9 timing and Fig12 display comparisons, existing native trial."""

import argparse
import hashlib
import json
import math
import statistics
import subprocess
import tempfile
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
DOI = "10.3390/en17112649"
PDF_SHA = "99947b7365d43dd235a6b51851acd031b167ff2a7843716eeda329625149ebaf"
PDF_BYTES = 7655586
PINS = {
    "benchmarks/ab7_fang.py": "40a86631b22e172a222f15782cca28cf52cc39beb24e324ed5e748f5ee33e52f",
    "benchmarks/ab4_fang.py": "5524b6f51d832fc5f818f9de1f93126f7284f69581a5f98a2f7b43d6695e7548",
    "benchmarks/ab7_bounds.py": "3b056e6927c669dc13b2969ef348b3af80c9c57a9cde0cc3480b4b6357e67b27",
    "examples/paper/fang_mfcc.md": (
        "389c099f8f15b68c923cd30dc6a56add0b0d9f45e816318752ffe5384f33f019"
    ),
    "examples/paper/fang_mfcc.json": (
        "5ac83d8fc6cd53af131a6d621f8d89e3f2d719285f230893c40d24dffc3980bb"
    ),
}
# Exact decoded RGB hashes of PDF embedded images; page render verifies panel ownership
# when PDF also contains repeated images invisible on previous/next pages.
IMAGES = {
    1: ("53d3d11adb5210a7d8873b7f35f654632af6215b2551fee2dfbb3e628997e27d", (1641, 604)),
    6: ("2cc2a47f085beda8b2402feb5aeaa3b541e992b435c94d36e7c4dddd399f7478", (1641, 560)),
    7: ("6f76f43905afd875bbe13aa32086e143cb905dd82bec5d83196f3b62abd090e8", (1641, 560)),
}
# image ordinal, side, axis top/bottom, A top/bottom, duration ms, reference event,
# existing ab7 native trial, source y/text mask excluding legend only.
CASES = {
    "12a": (6, 0, 60, 373, 0.25, -0.05, 2, 0.5, "f12_dpcc_half", (500, 790, 295, 365)),
    "12b": (6, 1, 60, 373, 0.25, -0.05, 2, 0.5, "f12_p1_half", (1285, 1580, 295, 365)),
    "12c": (7, 0, 13, 328, 0.5, -0.1, 2, 0.5, "f12_dpcc_double", (230, 430, 115, 153)),
    "12d": (7, 1, 13, 328, 0.5, -0.1, 2, 0.5, "f13b", (997, 1220, 115, 155)),
}
THRESHOLDS = (80, 110, 140)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def load_images(pdf):
    from PIL import Image

    path = Path(pdf).absolute()
    if not path.is_file() or path.resolve() != path or path.stat().st_size != PDF_BYTES:
        raise ValueError("exact unlinked Fang PDF required")
    raw = path.read_bytes()
    if sha(raw) != PDF_SHA or not raw.startswith(b"%PDF-"):
        raise ValueError("Fang original PDF identity differs")
    with tempfile.TemporaryDirectory() as tmp:
        source = Path(tmp) / "source.pdf"
        source.write_bytes(raw)
        prefix = Path(tmp) / "p"
        subprocess.run(
            ["pdfimages", "-f", "12", "-l", "13", "-png", str(source), str(prefix)],
            check=True,
            capture_output=True,
        )
        if len(list(Path(tmp).glob("p-*.png"))) != 10:
            raise ValueError("Fang embedded source image count differs")
        images = {}
        for n, (digest, size) in IMAGES.items():
            with Image.open(Path(tmp) / f"p-{n:03}.png") as im:
                if im.mode != "RGB" or im.size != size or sha(im.tobytes()) != digest:
                    raise ValueError("Fang embedded source RGB identity differs")
                images[n] = np.array(im, dtype=np.int16)
    return images


def mask(img, mode, t):
    r, g, b = img.transpose(2, 0, 1)
    if mode == "black":
        return np.maximum(np.maximum(r, g), b) < 75
    if mode == "blue":
        return (b - r > t) & (b - g > t)
    if mode == "red":
        return (r - g > t) & (r - b > t)
    raise ValueError("unknown Fang ink color")


def axes(side, n):
    return (203, 812) if side == 0 else (988, 1596)


def vertical_edge(img, xguess, ylo, yhi, mode):
    left = round(xguess) - 14
    right = round(xguess) + 15
    m = mask(img[ylo:yhi, left:right], mode, 100)
    counts = m.sum(axis=0)
    if counts.max() < 0.7 * (yhi - ylo):
        raise ValueError("Fang plotted step edge not identifiable")
    xs = np.flatnonzero(counts >= 0.8 * counts.max()) + left
    if len(xs) > 12 or xs[-1] - xs[0] > 12:
        raise ValueError("Fang plotted step edge ambiguous")
    return int(xs[0]), int(xs[-1])


def fig9_timing(img):
    out = {}
    for side, name in ((0, "dpcc"), (1, "mfcc")):
        x0, x1 = (206, 812) if side == 0 else (987, 1593)
        edge = x0 + (x1 - x0) * 0.5 / 2
        spans = {
            mode: vertical_edge(img, edge + (x1 - x0) * offset / 2, 165, 266, mode)
            for mode, offset in (("black", 0), ("red", 0.1), ("blue", 0.2))
        }
        # Independent edge thickness and axis-scale ±2 px sensitivity.
        bounds = {}
        for mode in ("red", "blue"):
            lo = spans[mode][0] - spans["black"][1] - 2
            hi = spans[mode][1] - spans["black"][0] + 2
            if lo < 0:
                raise ValueError("Fang plotted timing order not identifiable")
            bounds[mode + "_delay_ms"] = [lo * 2 / (x1 - x0 + 2), hi * 2 / (x1 - x0 - 2)]
        out[name] = bounds
    return out


def plateau(img, case, n):
    """Read a finite display midpoint window, not a sampled waveform."""
    ordinal, side, y0, y1, hi, lo, dur, event, _, legend = case
    x0, x1 = axes(side, ordinal)
    ylo = round(y0 + (hi - 0.15) / (hi - lo) * (y1 - y0))
    yhi = round(y0 + (hi - 0.05) / (hi - lo) * (y1 - y0))
    edge = vertical_edge(img, x0 + (x1 - x0) * event / dur, ylo, yhi, "black")
    center = sum(edge) / 2
    # Midpoint between nominal display ticks, relative to visible black edge.
    x = center + (n + 0.5) * 0.1 * (x1 - x0) / dur
    cols = (math.floor(x - 3), math.ceil(x + 3) + 1)
    if cols[0] <= x0 or cols[1] >= x1:
        return None
    crop = img[y0 + 2 : y1 - 1, cols[0] : cols[1]]
    bounds = []
    centers = []
    for t in THRESHOLDS:
        selected = mask(crop, "blue", t)
        if legend is not None:
            left, right, top, bottom = legend
            yy, xx = np.indices(selected.shape)
            selected &= ~(
                (xx + cols[0] >= left)
                & (xx + cols[0] <= right)
                & (yy + y0 + 2 >= top)
                & (yy + y0 + 2 <= bottom)
            )
        ys, xs = np.where(selected)
        if len(np.unique(xs)) < 3:
            return None  # missing/occluded; never fill from native
        ymin, ymax = int(ys.min()) + y0 + 2, int(ys.max()) + y0 + 2
        if ymin <= y0 + 4 or ymax >= y1 - 3:
            return None  # axis boundary censored
        if t == 110:
            centers.append(hi - (np.median(ys) + y0 + 2 - y0) * (hi - lo) / (y1 - y0))
        for dy0 in (-1, 1):
            for dy1 in (-1, 1):
                scale = (hi - lo) / (y1 + dy1 - y0 - dy0)
                bounds.append(
                    (hi - (ymax + 2 - y0 - dy0) * scale, hi - (ymin - 2 - y0 - dy0) * scale)
                )
    return float(centers[0]), (min(x[0] for x in bounds), max(x[1] for x in bounds))


def compare_case(images, key, case, trial):
    source = images[case[0]]
    duration, event, mode = case[6:9]
    info, rows = trial(mode)
    by_n = {r["n"]: r for r in rows}
    requested = round((duration - event) / 0.1)
    residual = []
    distance = []
    other_distance = []
    visible = []
    native = []
    for n in range(requested):
        observed = plateau(source, case, n)
        if observed is None:
            continue
        center, (lo, hi) = observed
        q = by_n[n]["q_a"]
        q1 = by_n[n + 1]["q_a"]
        visible.append((n, center, lo, hi))
        native.append(q)
        residual.append(q - center)
        distance.append(max(lo - q, q - hi, 0.0))
        other_distance.append(max(lo - q1, q1 - hi, 0.0))
    if len(visible) < 0.7 * requested or not distance:
        raise ValueError("Fang too few unambiguous displayed plateaus")
    tail = [v for v in visible if v[0] >= requested - 10]
    if not tail:
        raise ValueError("Fang no visible final-window midpoint")
    return dict(
        figure_panel=key,
        native_trial=mode,
        native_radius=info["radius"],
        native_gap_a=info["gap_a"],
        native_gap_v=info["gap_v"],
        requested_midpoints=requested,
        eligible_midpoints=len(visible),
        omitted_or_censored=requested - len(visible),
        native_start_in_display_envelope=sum(x == 0 for x in distance),
        native_next_in_display_envelope=sum(x == 0 for x in other_distance),
        native_start_max_distance_outside_a=max(distance),
        native_start_display_center_rms_a=math.sqrt(sum(x * x for x in residual) / len(residual)),
        native_next_max_distance_outside_a=max(other_distance),
        source_visible_midpoint_span_a=[min(v[2] for v in visible), max(v[3] for v in visible)],
        source_last_ten_display_midpoint_span_a=[min(v[2] for v in tail), max(v[3] for v in tail)],
        native_comparable_midpoint_span_a=[min(native), max(native)],
        source_last_ten_max_abs_error_center_a=max(abs(v[1] - 0.2) for v in tail),
        source_last_ten_median_center_a=statistics.median(v[1] for v in tail),
    )


def run(pdf):
    from benchmarks import ab7_fang

    for rel, d in PINS.items():
        if sha((ROOT / rel).read_bytes()) != d:
            raise ValueError("Fang existing native trial/transcription identity differs")
    images = load_images(pdf)
    cases = {key: compare_case(images, key, case, ab7_fang.trial) for key, case in CASES.items()}
    return dict(
        schema="oeal.fang-source-plateaus/1",
        doi=DOI,
        source_pdf_sha256=PDF_SHA,
        benchmark_sha256=sha(Path(__file__).read_bytes()),
        native_code_pins=PINS,
        embedded_rgb_identities=[
            dict(image_ordinal=n, sha256=d, size_px=size) for n, (d, size) in IMAGES.items()
        ],
        fig9_timing=fig9_timing(images[1]),
        source_midpoint_comparisons=cases,
        source_fit_preexisting_speed_proxy_rad_s=ab7_fang.OMEGA,
        scope=dict(
            source="blue trace ink at displayed plateau midpoints; not raw samples",
            timing="visible edge ordering only, not measured ADC/PWM latency",
            native="unretuned source-conditioned ab7 trial; next-epoch comparator",
            figure12d_native="Fig13b P1 double-inductance trial aligned by relative step epoch",
            no_fit_to_midpoints=True,
            science=False,
            hardware=False,
        ),
    )


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-pdf", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args(argv)
    out = args.out.absolute()
    if (
        out.exists()
        or out.is_symlink()
        or not out.parent.is_dir()
        or out.parent.resolve() != out.parent
    ):
        parser.error("fresh unlinked output file required")
    try:
        result = run(args.source_pdf)
        payload = json.dumps(result, indent=2, sort_keys=True, allow_nan=False) + "\n"
        with out.open("x", encoding="utf-8") as stream:
            stream.write(payload)
    except (ValueError, OSError, RuntimeError, ImportError, subprocess.CalledProcessError) as exc:
        parser.error(str(exc))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

"""Exact DLR author PDF Fig. 12 display-error audit, not a hardware replay."""

import argparse
import hashlib
import json
from pathlib import Path

import numpy as np

PDF_BYTES = 387471
PDF_SHA = "1e30d6505df0dcaf8c68d7fefc80a8f96ff0a5275c1636b6f4a429b9a044646f"
# zero ordinate, one positive tick ordinate and value (degrees).
# Revalidated against the vector tick strokes, page 3795 right column.
AXES = [
    (527.0792, 523.1171, 0.02),
    (551.4176, 548.0217, 0.1),
    (573.2089, 569.2468, 0.1),
    (602.3581, 597.2638, 0.05),
    (627.2618, 623.0171, 0.05),
    (651.8829, 648.2035, 0.1),
    (675.089, 670.5609, 0.1),
]
X_2 = 363.6319
X_7 = 495.9965  # verified five one-second tick spacings
X_SCALE = (X_7 - X_2) / 5
COLORS = {"uncompensated": (0.0, 0.0, 1.0), "observer": (1.0, 0.0, 0.0)}


def intersections(items, x, subdivisions):
    """All sampled drawing centerline intersections, not a forced single-valued interpolation."""
    lo = np.full(len(x), np.inf)
    hi = np.full(len(x), -np.inf)
    counts = np.zeros(len(x), dtype=int)
    u = np.linspace(0, 1, subdivisions + 1)
    for item in items:
        p = np.array([(z.x, z.y) for z in item[1:]])
        if item[0] == "l":
            points = p
        elif item[0] == "c":
            points = (
                (1 - u[:, None]) ** 3 * p[0]
                + 3 * (1 - u[:, None]) ** 2 * u[:, None] * p[1]
                + 3 * (1 - u[:, None]) * u[:, None] ** 2 * p[2]
                + u[:, None] ** 3 * p[3]
            )
        else:
            raise ValueError("unsupported source drawing command")
        for a, b in zip(points[:-1], points[1:], strict=True):
            if a[0] == b[0]:
                hit = np.flatnonzero(x == a[0])
                lo[hit] = np.minimum(lo[hit], min(a[1], b[1]))
                hi[hit] = np.maximum(hi[hit], max(a[1], b[1]))
                counts[hit] += 1
                continue
            hit = np.flatnonzero((x >= min(a[0], b[0])) & (x < max(a[0], b[0])))
            y = a[1] + (x[hit] - a[0]) / (b[0] - a[0]) * (b[1] - a[1])
            lo[hit] = np.minimum(lo[hit], y)
            hi[hit] = np.maximum(hi[hit], y)
            counts[hit] += 1
    return lo, hi, counts


def score(lo, hi, counts, zero, scale):
    # Bound every visible intersection, then expand by half a PDF point
    # for display/calibration uncertainty. Units from Sec. VI are degrees.
    mask = counts > 0
    a, b = (zero - hi[mask]) * scale, (zero - lo[mask]) * scale
    err = 0.5 * scale
    # Neighboring printed tick spacing is not perfectly uniform; allow
    # a further 10% calibration scale band (not a statistical CI).
    lower = a - err - 0.1 * abs(a)
    upper = b + err + 0.1 * abs(b)
    abs_lower = np.where((lower <= 0) & (upper >= 0), 0, np.minimum(abs(lower), abs(upper)))
    abs_upper = np.maximum(abs(lower), abs(upper))
    center = (a + b) / 2
    return {
        "coverage": int(sum(mask)),
        "multiple_intersections": int(sum(counts > 1)),
        "max_intersection_spread_deg": float(max(b - a)),
        "rms_center_deg": float(np.sqrt(np.mean(center**2))),
        "rms_interval_deg": [
            float(np.sqrt(np.mean(abs_lower**2))),
            float(np.sqrt(np.mean(abs_upper**2))),
        ],
        "peak_interval_deg": [float(max(abs_lower)), float(max(abs_upper))],
        "signed_mean_interval_deg": [float(np.mean(lower)), float(np.mean(upper))],
    }


def run(pdf):
    pdf = Path(pdf)
    if not pdf.is_file() or pdf.is_symlink() or pdf.stat().st_size != PDF_BYTES:
        raise ValueError("exact authorized source required")
    raw = pdf.read_bytes()
    if len(raw) != PDF_BYTES or hashlib.sha256(raw).hexdigest() != PDF_SHA:
        raise ValueError("exact authorized source required")
    try:
        import fitz
    except ImportError as exc:
        raise ValueError("optional PyMuPDF required for exact vector-path audit") from exc

    with fitz.open(stream=raw, filetype="pdf") as doc:
        if len(doc) != 7 or "3795" not in doc[-1].get_text():
            raise ValueError("unreviewed source edition")
        drawings = doc[-1].get_drawings()
    # Focus on common visible interval, excluding edges and avoiding any
    # assumption about original sample clock, alignment or servo timing.
    t = np.linspace(2.2, 7.4, 521)
    x = X_2 + (t - 2) * X_SCALE
    panels = []
    ticks = [
        d["rect"].y0
        for d in drawings
        if d["color"] == (0.0, 0.0, 0.0)
        and 363 < d["rect"].x0 < 364.5
        and d["rect"].width > 140
        and d["rect"].height < 0.01
        and len(d["items"]) == 2
    ]
    x_ticks = [
        part[1].x
        for d in drawings
        if d["color"] == (0.0, 0.0, 0.0)
        and 363 < d["rect"].x0 < 364
        and d["rect"].width > 140
        and 520 < d["rect"].y0 < 524
        and len(d["items"]) == 22
        for part in d["items"]
        if part[0] == "l" and abs(part[1].x - part[2].x) < 0.001 and abs(part[1].y - part[2].y) > 10
    ]
    if (
        len(x_ticks) != 6
        or max(abs(q - (X_2 + i * X_SCALE)) for i, q in enumerate(x_ticks)) > 0.005
    ):
        raise ValueError("horizontal tick calibration failed")
    for i, (zero, plus, val) in enumerate(AXES):
        if any(min(abs(q - y) for q in ticks) > 0.001 for y in (zero, plus)):
            raise ValueError("axis tick calibration failed")
        scale = val / (zero - plus)
        result = {"joint": i + 1, "degrees_per_point": scale}
        limits = (520 + 23 * i, 542 + 23 * i)
        for name, color in COLORS.items():
            paths = [
                d
                for d in drawings
                if d["color"] == color
                and 363 < d["rect"].x0 < 370
                and d["rect"].x1 > 509
                and limits[0] < d["rect"].y0 < limits[1]
                and len(d["items"]) > 50
            ]
            if len(paths) != 1:
                raise ValueError(f"unreviewed trace {i + 1} {name}: {len(paths)}")
            coarse = intersections(paths[0]["items"], x, 16)
            fine = intersections(paths[0]["items"], x, 64)
            # Fail closed on missing points, instead of reconstructing gaps.
            if min(fine[2]) == 0 or min(coarse[2]) == 0:
                raise ValueError("source trace has uncovered grid points")
            r = score(*fine, zero, scale)
            late = t >= 6.5
            r["late_display_window"] = score(*(v[late] for v in fine), zero, scale)
            c = score(*coarse, zero, scale)
            r["subdivision_rms_difference_deg"] = abs(r["rms_center_deg"] - c["rms_center_deg"])
            result[name] = r
        result["observer_rms_separated_lower"] = (
            result["observer"]["rms_interval_deg"][1]
            < result["uncompensated"]["rms_interval_deg"][0]
        )
        panels.append(result)
    return {
        "schema": "oeal.classic-letien-fig12-display/1",
        "doi": "10.1109/IROS.2008.4651049",
        "source_sha256": PDF_SHA,
        "time_grid_seconds": [float(t[0]), float(t[-1]), len(t)],
        "metric_scope": "PDF display paths; not original time series; separate experiment runs",
        "panels": panels,
        "hardware_acceptance": False,
        "original_experiment_reproduction": False,
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-pdf", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--verify-only", action="store_true")
    args = parser.parse_args(argv)
    try:
        if args.out.is_symlink() or (args.out.exists() and not args.verify_only):
            raise ValueError("result exists or is linked")
        payload = run(args.source_pdf)
        data = (json.dumps(payload, indent=2, sort_keys=True, allow_nan=False) + "\n").encode()
        if args.verify_only:
            if not args.out.is_file() or args.out.stat().st_size != len(data):
                raise ValueError("result differs from independent source replay")
            if args.out.read_bytes() != data:
                raise ValueError("result differs from independent source replay")
        else:
            with args.out.open("xb") as stream:
                stream.write(data)
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

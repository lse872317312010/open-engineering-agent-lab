"""Exact author-PDF vector histogram / bias consistency audit (Figures 5–8)."""

import argparse
import hashlib
import json
from pathlib import Path

import numpy as np

PDF_SHA = "4f4ac5ba2c9c5b22d7607039f34188729837f42bd90939309a33fd998c294006"
# Calibration from the printed axes at 200 dpi. Values are not sensor data.
# x limits, y zero/top, trace zero/positive tick, positive tick value, printed bias.
CAL = {
    7: {
        "SY": (415, 797, 1357, 1227, 247, 215, 5, 0.56),
        "SW": (918, 1299, 1357, 1227, 609, 559, 10, 1.47),
        "ST": (415, 797, 1551, 1420, 435, 408, 5, 0.79),
        "PM": (918, 1299, 1551, 1420, 789, 762, 5, 0.57),
    },
    8: {
        "SY": (415, 797, 1310, 1187, 237, 196, 10, -0.28),
        "SW": (918, 1299, 1310, 1187, 583, 542, 10, 0.07),
        "ST": (415, 797, 1504, 1381, 414, 374, 10, -0.25),
        "PM": (918, 1299, 1504, 1381, 755, 718, 10, 0.78),
    },
}
SCALE = 200 / 72


def moment_bounds(c, h, half):
    # Per-bin vertical bound ±1 rendered pixel; horizontal bin support
    # expanded by two pixels, conservatively accounting for visual axes.
    # Independent weights and values box; min/max fractional mean solved
    # by monotone bisection. This is conditional on all displayed bins.
    lo = np.maximum(0, h - 1)
    hi = h + 1

    def extremum(values, maximize):
        left, right = float(min(values)), float(max(values))
        for _ in range(60):
            mid = (left + right) / 2
            d = values - mid
            choose = np.where((d > 0) == maximize, hi, lo)
            if np.sum(choose * d) > 0:
                left = mid
            else:
                right = mid
        return (left + right) / 2

    return [extremum(c - half, False), extremum(c + half, True)]


def panel(drawings, page, name, cal):
    x0, x1, y0, yt, zero, plus, val, bias = cal
    limit = 5 if page == 7 else 8
    centers, heights, widths = [], [], []
    trace_dx, trace_y = [], []
    for path in drawings:
        color = path["color"]
        r = path["rect"]
        if path["fill"] == (0.0, 0.0, 0.5625):
            px = (r.x0 + r.x1) / 2 * SCALE
            py = r.y1 * SCALE
            if x0 < px < x1 and abs(py - y0) < 3:
                centers.append((px - x0) / (x1 - x0) * 2 * limit - limit)
                heights.append((r.y1 - r.y0) * SCALE)
                widths.append((r.x1 - r.x0) * SCALE)
        if color and color[0] > 0.9 and 0.4 < color[1] < 0.6 and 0.1 < color[2] < 0.3:
            # Separate the four orange deviation panels by ordinate.
            if abs((r.y0 + r.y1) / 2 * SCALE - zero) > 50:
                continue
            for item in path["items"]:
                if item[0] == "l":
                    p, q = item[1:]
                    trace_dx.append(q.x - p.x)
                    trace_y.append((zero - (p.y + q.y) / 2 * SCALE) / (zero - plus) * val)
    c, h, w = map(np.array, [centers, heights, widths])
    if len(c) < 20 or not trace_dx:
        raise ValueError("unreviewed vector extraction")
    hist_mean = float(np.average(c, weights=h))
    # Bars may have gaps; use neighbor-center spacing not visible width.
    spacing = float(np.median(np.diff(np.sort(c))))
    half = spacing / 2 + 2 * 2 * limit / (x1 - x0)
    bounds = moment_bounds(c, h, half)
    trace_mean = float(np.average(trace_y, weights=trace_dx))
    # Absolute-x variants are an explicit sensitivity to repeated/backtracking
    # vector segments. Not a reconstruction of discrete original samples.
    trace_abs = float(np.average(trace_y, weights=np.abs(trace_dx)))
    trace_unc = 2 * val / (zero - plus)
    trace_box = [min(trace_mean, trace_abs) - trace_unc, max(trace_mean, trace_abs) + trace_unc]
    mass = float(sum(h) * 0.15 / (y0 - yt))
    return dict(
        node=name,
        bar_count=len(c),
        displayed_mass=mass,
        approximate_mass_complete=bool(0.95 <= mass <= 1.05),
        mean_histogram_c=hist_mean,
        histogram_mean_interval_c=bounds,
        histogram_center_rmse_c=float(np.sqrt(np.average(c * c, weights=h))),
        signed_path_mean_c=trace_mean,
        absolute_path_mean_c=trace_abs,
        trace_mean_interval_c=trace_box,
        trace_net_x_pdf_points=float(sum(trace_dx)),
        published_bias_c=bias,
        histogram_bias_overlap=bool(bounds[0] <= bias + 0.005 and bounds[1] >= bias - 0.005),
        trace_bias_overlap=bool(trace_box[0] <= bias + 0.005 and trace_box[1] >= bias - 0.005),
    )


def run(pdf):
    if (
        pdf.is_symlink()
        or not pdf.is_file()
        or hashlib.sha256(pdf.read_bytes()).hexdigest() != PDF_SHA
    ):
        raise ValueError("exact authorized source required")
    try:
        import fitz
    except ImportError as exc:
        raise ValueError("optional PyMuPDF required for exact source replay") from exc
    with fitz.open(pdf) as doc:
        rows = {}
        for p, cals in CAL.items():
            drawings = doc[p].get_drawings()
            rows[str(p + 1)] = [panel(drawings, p, n, c) for n, c in cals.items()]
    return dict(
        doi="10.1109/TEC.2015.2473673",
        source_sha256=PDF_SHA,
        panels=rows,
        scope="Original manuscript Fig5/6 and Fig7/8 display-level bias consistency; "
        "conditional vector geometry only, not raw discrete temperature samples. "
        "No source plot reproduction or inferred losses.",
        source_figure_uncertainty="±1px bar height; half median bin spacing plus ±2px "
        "x-axis error; trace signed/absolute vector weighting + ±2px vertical error. "
        "Displayed support only, no excluded-tail/sample covariance guarantee.",
        hardware_acceptance=False,
        scientific_acceptance="not_evaluated",
    )


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-pdf", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args(argv)
    if args.out.exists() or args.out.is_symlink():
        raise ValueError("output must be fresh")
    args.out.write_text(json.dumps(run(args.source_pdf), indent=2) + "\n")


if __name__ == "__main__":
    main()

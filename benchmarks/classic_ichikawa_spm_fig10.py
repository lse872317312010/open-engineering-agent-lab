"""Ichikawa 2006 SPM Fig. 6/7/10 source plateau and error display comparison."""

import argparse
import hashlib
import json
import math
from pathlib import Path

import numpy as np

from benchmarks.classic_paper_components import ichikawa_euler_features, load

PDF_SHA = "3663a8ca10c4205bcb190a5ce27801d8eaab63f96e0fc63b595a482e44ebd998"
# Page at three pixels/PDF point, source tick y0 and y6mH/1.2ohm.
# Each ROI visually isolates one trace, no automatic line switching.
PANELS = {
    "fig6_no_load": (6, 393.5, 256.0, (1080, 1120, 312, 325), (1080, 1120, 325, 335)),
    "fig7_rated": (6, 892.5, 750.5, (1070, 1110, 808, 822), (1070, 1110, 822, 832)),
    "fig10_pre": (7, 966.5, 824.5, (285, 359, 874, 890), (285, 359, 891, 901)),
    "fig10_rated": (7, 966.5, 824.5, (480, 575, 884, 893), (480, 575, 891, 902)),
    "fig10_post": (7, 966.5, 824.5, (662, 735, 874, 890), (662, 735, 891, 901)),
}
ANGLES = {
    "fig6_no_load": (6, 532.0, 484.0, (1060, 1508, 516, 543)),
    "fig7_rated": (6, 1035.0, 986.0, (1055, 1514, 1017, 1047)),
    "fig10_load_change": (7, 1110.0, 1059.0, (280, 743, 1095, 1121)),
}


def centers(a, region, threshold, max_dark):
    x0, x1, y0, y1 = region
    med = []
    ink = []
    for x in range(x0, x1 + 1):
        yy = np.flatnonzero(a[y0 : y1 + 1, x] < threshold) + y0
        if 0 < len(yy) <= max_dark:
            med.append(float(np.median(yy)))
            ink.extend(yy.tolist())
    if len(med) < 0.8 * (x1 - x0 + 1):
        raise ValueError("insufficient original trace support")
    return np.array(med), np.array(ink), x1 - x0 + 1


def value_box(ys, zero, top, full, padding):
    # independent trace and axis tick calibration boxes, not statistical CIs.
    v = [
        (z - y) * full / (z - t)
        for z in (zero - padding, zero + padding)
        for t in (top - padding, top + padding)
        for y in (min(ys) - padding, max(ys) + padding)
    ]
    return [float(min(v)), float(max(v))]


def overlap(a, b):
    return a[0] <= b[1] and b[0] <= a[1]


def plateau(a, region, zero, top, full):
    med, ink, total = centers(a, region, 100, 7)
    return {
        "median": float((zero - np.median(med)) * full / (zero - top)),
        "centerline_interval_pad2": value_box(med, zero, top, full, 2),
        "centerline_interval_pad4": value_box(med, zero, top, full, 4),
        "stroke_interval_pad2": value_box(ink, zero, top, full, 2),
        "accepted_columns": len(med),
        "display_columns": total,
    }


def equivalent_zoh(r, inductance, h=0.0002):
    """SPM isotropic RL held-voltage conversion under explicit zero rotating speed."""
    a = 1 - h * r / inductance
    b = h / inductance
    if not 0 < a < 1:
        raise ValueError("outside scalar exact-hold inverse")
    # If Euler-fitted A,B came from a true scalar ZOH pair, the inverse is
    # R=(1-A)/B, L=-Rh/log A. No actual rotor speed or hardware assumed.
    rr = (1 - a) / b
    ll = -rr * h / math.log(a)
    return a, b, rr, ll


def run(pdf):
    if hashlib.sha256(pdf.read_bytes()).hexdigest() != PDF_SHA:
        raise ValueError("exact authorized source required")
    import fitz

    pages = {}
    with fitz.open(pdf) as doc:
        if len(doc) != 10:
            raise ValueError("unreviewed source edition")
        for n in (6, 7):
            p = doc[n].get_pixmap(matrix=fitz.Matrix(3, 3), colorspace=fitz.csGRAY)
            pages[n] = np.frombuffer(p.samples, dtype=np.uint8).reshape(p.height, p.width)
            if pages[n].shape != (2376, 1782):
                raise ValueError("unreviewed source raster")
    model = load("ichikawa")
    records = {}
    for name, (n, z, t, lroi, rroi) in PANELS.items():
        inductance = plateau(pages[n], lroi, z, t, 6.0)
        r = plateau(pages[n], rroi, z, t, 1.2)
        a, b, rr, ll = equivalent_zoh(r["median"], inductance["median"] * 1e-3)
        features = ichikawa_euler_features(a, a, b, 0.0, 0.0, b)
        generated = model.step(features, {})["outputs"]
        records[name] = {
            "L_mH": inductance,
            "R_ohm": r,
            "generated_euler_from_display_center": generated,
            "generated_recovery_error": max(
                abs(generated["r_est"] - r["median"]),
                abs(generated["l_min"] - inductance["median"] * 1e-3),
                abs(generated["l_max"] - inductance["median"] * 1e-3),
            ),
            "scalar_zoh_inverse_sensitivity": {
                "R_ohm": rr,
                "L_mH": ll * 1e3,
                "L_difference_mH": inductance["median"] - ll * 1e3,
                "max_pair_reference_error": max(
                    abs(math.exp(-rr / ll * 0.0002) - a),
                    abs(-math.expm1(-rr / ll * 0.0002) / rr - b),
                ),
            },
        }
    comparisons = []
    for a, b in (
        ("fig6_no_load", "fig7_rated"),
        ("fig6_no_load", "fig10_pre"),
        ("fig7_rated", "fig10_rated"),
        ("fig6_no_load", "fig10_post"),
        ("fig10_pre", "fig10_rated"),
        ("fig10_post", "fig10_rated"),
    ):
        c = {"first": a, "second": b}
        for param in ("L_mH", "R_ohm"):
            x, y = records[a][param], records[b][param]
            c[param] = {
                "median_delta": y["median"] - x["median"],
                "pad2_overlap": overlap(
                    x["centerline_interval_pad2"], y["centerline_interval_pad2"]
                ),
                "pad4_overlap": overlap(
                    x["centerline_interval_pad4"], y["centerline_interval_pad4"]
                ),
            }
        comparisons.append(c)
    angles = {}
    for name, (n, z, t, roi) in ANGLES.items():
        out = []
        for threshold in (80, 120, 160):
            med, ink, total = centers(pages[n], roi, threshold, 18)
            nominal = (z - med) * 20 / (z - t)
            out.append(
                {
                    "threshold": threshold,
                    "accepted_columns": len(med),
                    "display_columns": total,
                    "centerline_nominal_deg": [float(min(nominal)), float(max(nominal))],
                    "nominal_centerline_columns_outside_3deg": int(sum(abs(nominal) > 3)),
                    "centerline_interval_pad2_deg": value_box(med, z, t, 20.0, 2),
                    "stroke_interval_pad2_deg": value_box(ink, z, t, 20.0, 2),
                }
            )
        angles[name] = out
    return {
        "schema": "oeal.classic-ichikawa-spm-display/1",
        "doi": "10.1109/TIE.2006.870875",
        "source_sha256": PDF_SHA,
        "records": records,
        "comparisons": comparisons,
        "angle_display": angles,
        "scope": "SPM 500rpm displays; no measured signals or identification replay",
        "hardware_acceptance": False,
        "original_experiment_reproduction": False,
    }


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source-pdf", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    args = p.parse_args()
    args.out.write_text(
        json.dumps(run(args.source_pdf), indent=2, sort_keys=True, allow_nan=False) + "\n"
    )


if __name__ == "__main__":
    main()

"""Colgate/Brown exact Fig. 4 empirical Z-width vs ideal passivity screen."""

import argparse
import hashlib
import json
import math
from pathlib import Path

import numpy as np

from benchmarks.classic_paper_components import colgate_features, load

PDF_BYTES = 65606
PDF_SHA = "7d49a321b762d768ce32530d3a62813fcbbdb9b18e31ae7631dbcf0d050c0ee2"
# Exact PDF drawing order, reviewed against the legend and printed axes.
# Four groups: engaged 1 kHz, engaged 100 Hz, disengaged 1 kHz, disengaged 100 Hz.
# The 0.25-point square vectors are the source's plotted markers, not raw measurements.
PANELS = {
    "4a": ((70, 76, 83, 89, 94), (94, 100, 108, 113), False, 900000),
    "4b": ((225, 231, 238, 244, 249), (249, 255, 263, 268), False, 8000),
    "4c": ((385, 394, 401, 407, 412), (412, 418, 426, 431), True, 900000),
    "4d": ((545, 554, 561, 567, 572), (572, 578, 586, 591), True, 8000),
}


def required_b(k, b_virtual, period, tau):
    """Eq. (4) and (6), using physical rotary units."""
    return k * period / 2 + max(-b_virtual, b_virtual * period / (2 * tau + period))


def grid_required_b(k, b_virtual, period, tau):
    # Independent Eq. (1) complex transfer function, including removable DC limit.
    theta = np.linspace(0.001, math.pi, 2049)
    z = np.exp(1j * theta)
    h = k + b_virtual * (z - 1) / ((tau + period) * z - tau)
    rhs = period / 2 * np.real((1 - 1 / z) * h) / (2 * np.sin(theta / 2) ** 2)
    return max(float(np.max(rhs)), k * period / 2 - b_virtual)


def marker_box(k, b, dk, db, period, tau):
    # Rectangular digitization sensitivity, including B=0 if the interval spans it.
    bvals = [b - db, b + db]
    if bvals[0] <= 0 <= bvals[1]:
        bvals.append(0)
    vals = [required_b(kk, bb, period, tau) for kk in (max(0, k - dk), k + dk) for bb in bvals]
    return [min(vals), max(vals)]


def center(rect):
    return ((rect.x0 + rect.x1) / 2, (rect.y0 + rect.y1) / 2)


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
        raise ValueError("optional PyMuPDF required for exact vector-marker audit") from exc

    with fitz.open(stream=raw, filetype="pdf") as doc:
        if len(doc) != 6:
            raise ValueError("unreviewed source edition")
        drawings = doc[4].get_drawings()
    if len(drawings) != 633:
        raise ValueError("unreviewed source vector layout")
    models = {0.001: load("colgate"), 0.01: load("colgate_slow")}
    rows = []
    groups = []
    model_errors = []
    for panel, (indexes, axes, filtered, cpr) in PANELS.items():
        y_zero, y_top, x_left, x_right = (drawings[i]["rect"] for i in axes)
        if any(d["fill"] != (0.0, 0.0, 0.0) for d in (drawings[i] for i in axes)):
            raise ValueError("unreviewed axis strokes")
        x0 = center(x_left)[0]
        y0 = center(y_zero)[1]
        b_scale = 2.5 / (center(x_right)[0] - x0)
        k_scale = 600 / (y0 - center(y_top)[1])
        # Conservative half-point vector marker and graphical axis calibration interval.
        db, dk = 0.5 * b_scale, 0.5 * k_scale
        for j in range(4):
            engaged = j < 2
            period = 0.001 if j % 2 == 0 else 0.01
            tau = 1 / (2 * math.pi * 30) if filtered else 0.0
            # If 30 Hz means the digital -3dB cutoff for the specific backward
            # difference lowpass, its Eq. (5) time constant is different.
            digital_tau = (
                period * (math.sqrt(1 + 1 / math.sin(math.pi * 30 * period) ** 2) - 1) / 2
                if filtered
                else 0.0
            )
            own = []
            for idx in range(indexes[j], indexes[j + 1]):
                d = drawings[idx]
                r = d["rect"]
                if (
                    d["fill"] != (0.0, 0.0, 0.0)
                    or abs(r.width - 0.25) > 0.001
                    or abs(r.height - 0.25) > 0.001
                ):
                    raise ValueError("unreviewed plotted marker")
                x, y = center(r)
                b = (x - x0) * b_scale - 0.5
                k = (y0 - y) * k_scale
                if k < -1e-12 or not -0.51 < b < 2.01:
                    raise ValueError("marker outside printed axes")
                k = max(0.0, k)
                req = required_b(k, b, period, tau)
                independent = grid_required_b(k, b, period, tau)
                nominal_box = marker_box(k, b, dk, db, period, tau)
                digital_box = marker_box(k, b, dk, db, period, digital_tau)
                box = [min(nominal_box[0], digital_box[0]), max(nominal_box[1], digital_box[1])]
                row = {
                    "panel": panel,
                    "configuration": j + 1,
                    "physical_damper_engaged": engaged,
                    "filter": filtered,
                    "encoder_cpr": cpr,
                    "period_s": period,
                    "marker_index": idx,
                    "k_nm_per_rad": k,
                    "B_nms_per_rad": b,
                    "k_uncertainty": dk,
                    "B_uncertainty": db,
                    "positive_stiffness_marker": k > dk,
                    "nominal_required_b": req,
                    "eq1_grid_error": abs(req - independent),
                    "digital_cutoff_eq1_grid_error": abs(
                        required_b(k, b, period, digital_tau)
                        - grid_required_b(k, b, period, digital_tau)
                    ),
                    "required_b_display_interval": box,
                    "nominal_damper_alone_insufficient": bool(engaged and k > dk and box[0] > 0.22),
                }
                # Reuse existing generated component only in its admitted unfiltered domain.
                if not filtered and k > 0 and abs(b) <= 1:
                    out = models[period].step(colgate_features(0.0, k, b, 0.22), {"prev": 0.0})
                    error = abs(out["outputs"]["margin"] - (0.22 - req))
                    row["generated_eq4_margin_error"] = error
                    model_errors.append(error)
                own.append(row)
                rows.append(row)
            pos = [r for r in own if r["positive_stiffness_marker"]]
            zero = [r for r in own if not r["positive_stiffness_marker"]]
            groups.append(
                {
                    "panel": panel,
                    "configuration": j + 1,
                    "physical_damper_engaged": engaged,
                    "filter": filtered,
                    "encoder_cpr": cpr,
                    "period_s": period,
                    "nominal_tau_s": tau,
                    "digital_cutoff_tau_s": digital_tau,
                    "marker_count": len(own),
                    "positive_marker_count": len(pos),
                    "max_plotted_stiffness_interval": [
                        max(r["k_nm_per_rad"] for r in pos) - dk,
                        max(r["k_nm_per_rad"] for r in pos) + dk,
                    ],
                    "max_positive_marker_B_interval": [
                        max(r["B_nms_per_rad"] for r in pos) - db,
                        max(r["B_nms_per_rad"] for r in pos) + db,
                    ],
                    "first_zero_marker_B": min(r["B_nms_per_rad"] for r in zero),
                    "damper_only_insufficient_count": sum(
                        r["nominal_damper_alone_insufficient"] for r in pos
                    ),
                }
            )
    engaged_positive = [
        r for r in rows if r["physical_damper_engaged"] and r["positive_stiffness_marker"]
    ]
    comparisons = []
    for i in range(0, len(groups), 4):
        for a, c in ((groups[i], groups[i + 2]), (groups[i + 1], groups[i + 3])):
            comparisons.append(
                {
                    "panel": a["panel"],
                    "period_s": a["period_s"],
                    "peak_k_separated_higher": a["max_plotted_stiffness_interval"][0]
                    > c["max_plotted_stiffness_interval"][1],
                    "positive_B_extent_separated_higher": a["max_positive_marker_B_interval"][0]
                    > c["max_positive_marker_B_interval"][1],
                }
            )
    return {
        "schema": "oeal.classic-colgate-fig4/1",
        "doi": "10.1109/ROBOT.1994.351077",
        "source_sha256": PDF_SHA,
        "nominal_external_damper_nms_per_rad": 0.22,
        "scope": "one subject, plotted markers; no raw trial data or total physical damping",
        "groups": groups,
        "engaged_positive_marker_count": len(engaged_positive),
        "damper_only_insufficiency_sensitivity": {
            str(b): sum(r["required_b_display_interval"][0] > b for r in engaged_positive)
            for b in (0.198, 0.22, 0.242)
        },
        "damper_paired_display_comparisons": comparisons,
        "markers": rows,
        "generated_component_checks": len(model_errors),
        "max_generated_component_error": max(model_errors),
        "max_eq1_grid_error": max(
            max(r["eq1_grid_error"], r["digital_cutoff_eq1_grid_error"]) for r in rows
        ),
        "hardware_acceptance": False,
        "original_experiment_reproduction": False,
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-pdf", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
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

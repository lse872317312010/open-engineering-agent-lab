"""Zmood/Holmes 2003 exact source Fig. 9/11 frequency-domain audit."""

import argparse
import hashlib
import json
import math
from pathlib import Path

import numpy as np

PDF_BYTES = 924843
PDF_SHA = "b3bd83b4040d0365fec30c6e0639ee3ff6f18f476f517ad80fe70dc6a874221d"
W0 = 2 * math.pi * 50
# Four-times PDF-point raster crops. Regions are visually read from source,
# deliberately away from grid intersections and legend. No fitting to the curves.
MAG_REGIONS = [
    (400, 294, 304),
    (450, 250, 261),
    (480, 148, 170),
    (505, 158, 182),
    (540, 260, 275),
    (580, 289, 302),
]
PHASE_REGIONS = [
    (400, 540, 554),
    (450, 512, 524),
    (465, 502, 514),
    (480, 501, 514),
    (505, 680, 695),
    (540, 674, 688),
    (580, 649, 662),
    (650, 622, 636),
]
# Printed Eq. 10 plus two explicit alternatives; none silently replaces the source.
BRANCHES = {
    "printed_eq10": (2.0, 2.0),
    "double_numerator": (4.0, 2.0),
    "half_denominator_damping": (2.0, 1.0),
}


def response(w, branch):
    numerator, damping = BRANCHES[branch]
    s = 1j * np.asarray(w)
    return 1 + numerator * 10 * 9 * s / (s * s + damping * 9 * s + W0**2)


def state_response(w, branch):
    """Independent oscillator state-space realization at the same frequency."""
    numerator, damping = BRANCHES[branch]
    a = np.array([[0.0, 1.0], [-(W0**2), -damping * 9]])
    b = np.array([0.0, 1.0])
    c = np.array([0.0, numerator * 10 * 9])
    return 1 + c @ np.linalg.solve(1j * w * np.eye(2) - a, b)


def raster(page, clip):
    import fitz

    pixels = page.get_pixmap(
        matrix=fitz.Matrix(4, 4), clip=fitz.Rect(*clip), colorspace=fitz.csGRAY
    )
    return np.frombuffer(pixels.samples, dtype=np.uint8).reshape(pixels.height, pixels.width)


def feature(a, x, lower, upper, axis, kind):
    # Dark centerline in the visually isolated strip; reject an empty strip.
    ys = np.flatnonzero(np.mean(a[lower : upper + 1, x - 1 : x + 2], axis=1) < 100) + lower
    if not len(ys):
        raise ValueError("missing original plotted feature")
    left, right, zero, top, top_value = axis
    # ±4 pixels in x and y for source trace/axis calibration. Conditional,
    # not a statistical interval. Potential source drawing skew is included.
    w = [10 ** (1 + 3 * (xx - left) / (right - left)) for xx in (x - 4, x + 4)]
    value = [(zero - yy) * top_value / (zero - top) for yy in (max(ys) + 4, min(ys) - 4)]
    out = {"kind": kind, "w_rad_s_interval": w, "display_interval": value, "branches": {}}
    for branch in BRANCHES:
        h = response(np.linspace(*w, 201), branch)
        v = 20 * np.log10(abs(h)) if kind == "magnitude_db" else np.angle(h, deg=True)
        envelope = [float(min(v)), float(max(v))]
        out["branches"][branch] = {
            "prediction_interval": envelope,
            "state_reference_max_error": float(
                max(
                    abs(response(q, branch) - state_response(q, branch))
                    for q in np.linspace(*w, 201)
                )
            ),
            "overlap": bool(value[0] <= envelope[1] and envelope[0] <= value[1]),
        }
    return out


def proportional_loop(w, gain_v, inductance, resistance=2.0):
    s = 1j * np.asarray(w)
    # Fig.7 measured-feedback port; source Fig.11 explicitly models 100 kHz LPF.
    return gain_v / (resistance + inductance * s) / (1 + s / (2 * math.pi * 100000))


def crossover(gain_v, inductance):
    left, right = 0.0, 1e6
    for _ in range(70):
        mid = (left + right) / 2
        if abs(proportional_loop(mid, gain_v, inductance)) > 1:
            left = mid
        else:
            right = mid
    w = (left + right) / 2
    return {
        "gain_v": gain_v,
        "inductance_h": inductance,
        "crossover_rad_s": w,
        "crossover_hz": w / (2 * math.pi),
        "phase_margin_deg": 180
        + float(np.angle(proportional_loop(w, gain_v, inductance), deg=True)),
        "dc_db": float(20 * np.log10(abs(proportional_loop(0, gain_v, inductance)))),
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
        raise ValueError("optional PyMuPDF required for exact source-raster audit") from exc

    with fitz.open(stream=raw, filetype="pdf") as doc:
        if len(doc) != 9:
            raise ValueError("unreviewed source edition")
        p9 = raster(doc[3], (310, 315, 552, 512))
        p11 = raster(doc[4], (315, 65, 553, 274))
    if p9.shape != (788, 968) or p11.shape != (836, 952):
        raise ValueError("unreviewed source crop dimensions")
    features = [feature(p9, *r, (62, 924, 320, 29, 30), "magnitude_db") for r in MAG_REGIONS]
    features.extend(feature(p9, *r, (62, 928, 600.5, 454, 100), "phase_deg") for r in PHASE_REGIONS)
    # Independently read the actual peak, using the narrow source ROI and
    # excluding the adjacent vertical grid stroke.
    ys, _ = np.where(p9[60:111, 489:498] < 100)
    if not len(ys):
        raise ValueError("missing source resonant peak")
    py = 60 + int(min(ys))
    peak_y_interval = [(320 - (py + 4)) * 30 / (320 - 29), (320 - (py - 4)) * 30 / (320 - 29)]
    peak_branches = {k: float(20 * np.log10(abs(response(W0, k)))) for k in BRANCHES}
    # Fig.11 0 dB crossover dotted marker, verified through the label column.
    # Printed ticks x=60 (~10rad/s), x=913 (~1e4rad/s), y=43 (80 dB), y=298 (0 dB).
    col = np.flatnonzero(np.sum(p11[302:343, 704:720] < 100, axis=0) > 5) + 704
    if not len(col):
        raise ValueError("missing original crossover annotation")
    # Whole reviewed strip ±4px bounds, not forced to exact marker center.
    cross_x = [float(min(col) - 4), float(max(col) + 4)]
    cross_interval = [10 ** (1 + 3 * (x - 60) / (913 - 60)) for x in cross_x]
    # Display low-frequency proportional plateau witness. At x=290 the
    # curve is near 64 rad/s, outside the legend and well below crossover.
    plateau_y = np.flatnonzero(np.mean(p11[228:242, 289:292], axis=1) < 100) + 228
    if not len(plateau_y):
        raise ValueError("missing source plateau")
    plateau_db = [
        (298 - (float(max(plateau_y)) + 4)) * 80 / (298 - 43),
        (298 - (float(min(plateau_y)) - 4)) * 80 / (298 - 43),
    ]
    plateau_w = [10 ** (1 + 3 * (x - 60) / (913 - 60)) for x in (286, 294)]
    cases = {
        "paper_table_5mH_full_bus": crossover(20, 0.005),
        "half_bus_5mH_sensitivity": crossover(10, 0.005),
        "full_bus_10mH_sensitivity": crossover(20, 0.01),
    }
    for c in cases.values():
        c["overlap_display_crossover"] = (
            cross_interval[0] <= c["crossover_rad_s"] <= cross_interval[1]
        )
        pmag = 20 * np.log10(
            abs(proportional_loop(np.array(plateau_w), c["gain_v"], c["inductance_h"]))
        )
        c["plateau_prediction_db"] = [float(min(pmag)), float(max(pmag))]
        c["overlap_display_plateau"] = bool(
            plateau_db[0] <= max(pmag) and min(pmag) <= plateau_db[1]
        )
    return {
        "schema": "oeal.classic-zmood-bode/1",
        "doi": "10.1109/TPEL.2003.810852",
        "source_sha256": PDF_SHA,
        "fig9_features": features,
        "fig9_peak_display_db": peak_y_interval,
        "fig9_peak_predictions_db": peak_branches,
        "fig9_overlap_counts": {
            k: sum(f["branches"][k]["overlap"] for f in features) for k in BRANCHES
        },
        "fig11_display_crossover_rad_s": cross_interval,
        "fig11_display_crossover_hz": [q / (2 * math.pi) for q in cross_interval],
        "fig11_text_crossover_hz": 3000,
        "fig11_plateau_display_db": plateau_db,
        "fig11_plateau_rad_s": plateau_w,
        "table_I_eq13_pwm_critical_kp": 4 * 0.005 * 1000 / 200,
        "table_I_kp": 0.1,
        "max_state_reference_error": max(
            v["state_reference_max_error"] for f in features for v in f["branches"].values()
        ),
        "fig11_cases": cases,
        "fig11_source_sensor_cutoff_hz_model_only": 100000,
        "scope": "source frequency plots and analytic sensitivity; not switched simulation",
        "hardware_acceptance": False,
        "original_experiment_reproduction": False,
    }


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source-pdf", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--verify-only", action="store_true")
    args = p.parse_args(argv)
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
        p.error(str(exc))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

"""Original Jansen/Lorenz Fig. 10 saliency-modulation normalization audit."""

import argparse
import hashlib
import json
from pathlib import Path

import numpy as np

from benchmarks.classic_paper_components import jansen_hfi_features, load

PDF_BYTES = 806131
PDF_SHA = "a65b45673db477028f89ed7462e42df3d7ab91af99f7b11b8cab1fab580f0c34"
# Page 245 at 3 pixels/PDF point. Visually reviewed marker centers.
# x, mean inductance diamond, absolute modulation circle,
# ratio triangle, ratio square. Adjacent/merged ratio markers are
# deliberately represented by a common expanded interval, not split.
MARKERS = [
    (1073, 248, 548, 381, 413),
    (1131, 283, 541, 331, 340),
    (1174, 319, 545, 305, 305),
    (1218, 344, 545, 282, 282),
    (1277, 375, 553, 279, 283),
    (1320, 379, 557, 293, 287),
    (1365, 390, 564, 331, 325),
    (1409, 415, 578, 391, 360),
    (1453, 442, 588, 434, 381),
]
AX_X = (1071.0, 1510.0)
AX_Y = (237.0, 612.0)
RATIO_MAX = 0.14
INDUCTANCE_MAX_MH = 3.5


def ratio_box(mean, modulation, factor):
    if mean[0] <= 0 or modulation[0] < 0 or factor <= 0:
        raise ValueError("nonphysical graphical interval")
    return [modulation[0] / (factor * mean[1]), modulation[1] / (factor * mean[0])]


def overlap(a, b):
    return a[0] <= b[1] and b[0] <= a[1]


def box_y(y, uncertainty, maximum):
    return [
        (AX_Y[1] - y - uncertainty) * maximum / (AX_Y[1] - AX_Y[0]),
        (AX_Y[1] - y + uncertainty) * maximum / (AX_Y[1] - AX_Y[0]),
    ]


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
        raise ValueError("optional PyMuPDF required for original display audit") from exc

    with fitz.open(stream=raw, filetype="pdf") as doc:
        if len(doc) != 8:
            raise ValueError("unreviewed source edition")
        pix = doc[5].get_pixmap(matrix=fitz.Matrix(3, 3), colorspace=fitz.csGRAY)
        raster = np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.height, pix.width)
    if raster.shape != (2381, 1841):
        raise ValueError("unreviewed source raster")
    # Printed axes 100..100000 Hz logarithmic, left ratio 0..0.14,
    # right 0..3.5 mH. Eight-pixel marker + calibration box, expanded
    # for adjoining ratio glyphs; this is display geometry, not uncertainty in raw measurements.
    records = []
    existing = load("jansen")
    for i, (x, mean_y, delta, rl, rz) in enumerate(MARKERS):
        for y in (mean_y, delta, rl, rz):
            if np.count_nonzero(raster[y - 4 : y + 5, x - 5 : x + 6] < 100) < 8:
                raise ValueError("unreviewed marker position")
        freq_box = [10 ** (2 + 3 * (q - AX_X[0]) / (AX_X[1] - AX_X[0])) for q in (x - 5, x + 5)]
        mean = box_y(mean_y, 8, INDUCTANCE_MAX_MH)
        mod = box_y(delta, 8, INDUCTANCE_MAX_MH)
        merged = abs(rl - rz) <= 10
        if merged:
            a, b = sorted((rl, rz))
            ratio = [box_y(b, 8, RATIO_MAX)[0], box_y(a, 8, RATIO_MAX)[1]]
            ratio_l = ratio_z = ratio
        else:
            ratio_l, ratio_z = box_y(rl, 8, RATIO_MAX), box_y(rz, 8, RATIO_MAX)
        full = ratio_box(mean, mod, 1)
        half = ratio_box(mean, mod, 2)
        row = {
            "marker": i + 1,
            "frequency_hz_interval": freq_box,
            "mean_inductance_mH_interval": mean,
            "modulation_mH_interval": mod,
            "ratio_L_display_interval": ratio_l,
            "ratio_Z_display_interval": ratio_z,
            "ratio_markers_unresolved": merged,
            "full_modulation_over_mean_interval": full,
            "half_modulation_over_mean_interval": half,
            "full_overlap": overlap(full, ratio_l),
            "half_overlap": overlap(half, ratio_l),
            "impedance_and_inductance_ratio_overlap": overlap(ratio_l, ratio_z),
        }
        # Only the two plot markers containing the already admitted 500
        # and 1000 Hz source-clock fixture. Input 1 V is a normalization
        # for ideal ratio algebra, not the author's excitation voltage.
        nominal = next((f for f in (500.0, 1000.0) if freq_box[0] <= f <= freq_box[1]), None)
        if nominal is not None:
            lm = sum(mean) / 2 * 1e-3
            dm = sum(mod) / 2 * 1e-3
            checks = {}
            for name, factor in (("full", 1.0), ("half", 2.0)):
                low, high = lm - dm / factor, lm + dm / factor
                # Independent tensor reciprocal axis arithmetic.
                independent = (1 / low - 1 / high) / (1 / low + 1 / high)
                out = existing.step(
                    jansen_hfi_features(1.0, low, high, nominal, 0.0, 0.0, 0.0, 0.0, 0), {}
                )["outputs"]
                ratio = out["i1"] / out["i0"]
                checks[name] = {
                    "ideal_current_ratio": ratio,
                    "independent_tensor_ratio": independent,
                    "error": abs(ratio - independent),
                    "overlaps_display_ratio": ratio_l[0] <= ratio <= ratio_l[1],
                }
            row["native_generated_ideal_ratio_checks"] = {
                "normalized_input_voltage_v": 1.0,
                "carrier_hz": nominal,
                "branches": checks,
            }
        records.append(row)
    return {
        "schema": "oeal.classic-jansen-fig10/1",
        "doi": "10.1109/28.370269",
        "source_sha256": PDF_SHA,
        "scope": "modification #2, locked rotor, d-axis ~0.100 Arms; display markers",
        "records": records,
        "full_overlap_count": sum(r["full_overlap"] for r in records),
        "half_overlap_count": sum(r["half_overlap"] for r in records),
        "ratio_markers_unresolved_count": sum(r["ratio_markers_unresolved"] for r in records),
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

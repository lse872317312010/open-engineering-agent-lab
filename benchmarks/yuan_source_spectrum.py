"""Yuan Fig13 independent source spectral display, not original FFT replay."""

import argparse
import hashlib
import itertools
import json
import os
import tempfile
from pathlib import Path

import numpy as np

DOI = "10.1109/TIE.2025.3567673"
PDF_SHA = "57f002de7fcaef7a4af2ee404d61f52983da3fe3e3e0b579d5a6f98e80c028e5"
PDF_BYTES = 7503018
RGB_SHA = "1950bbcc097383aebe55189767be4694696e8a18f56c535e4fbd17679b19f2de"
# Source visual calibration per panel, top, zero y, 100% y, zero x, 1kHz x.
CAL = (
    (10, 632, 512, 173.5, 1325),
    (773, 1379, 1271, 173, 1323),
    (1513, 2133, 2005.5, 173, 1322),
    (2263, 2882, 2711, 174, 1324),
)
FREQS = tuple(range(0, 997, 12))
SELECT = (36, 60, 72, 336, 348, 360, 492, 504, 648)


def sha(b):
    return hashlib.sha256(b).hexdigest()


def source(path):
    p = Path(path).absolute()
    if not p.is_file() or p.resolve() != p or p.stat().st_size != PDF_BYTES:
        raise ValueError("exact unlinked Yuan source PDF required")
    raw = p.read_bytes()
    if sha(raw) != PDF_SHA:
        raise ValueError("Yuan source bytes differ")
    return raw


def raster(raw):
    import fitz

    doc = fitz.open(stream=raw, filetype="pdf")
    if len(doc) != 11 or not any(
        x[0] == 596 and x[2:4] == (1359, 3038) for x in doc[8].get_images()
    ):
        raise ValueError("Yuan original Fig13 image not found")
    p = fitz.Pixmap(fitz.csRGB, fitz.Pixmap(doc, 596))
    if (p.width, p.height) != (1359, 3038) or sha(p.samples) != RGB_SHA:
        raise ValueError("Yuan original spectrum RGB differs")
    return np.frombuffer(p.samples, np.uint8).reshape(3038, 1359, 3).astype(int)


def read_panel(im, cal):
    top, y0, y100, x0, x1000 = cal
    r, g, b = im[top : y0 + 1].transpose(2, 0, 1)
    rows = {}
    for threshold in (25, 35, 45):
        m = (b - g > 20) & (g - r > threshold) & (b - r > 70)
        for f in FREQS:
            x = round(x0 + f / 1000 * (x1000 - x0))
            for shift in (-1, 0, 1):
                xx = x + shift
                # Only local hue support, no adjacent-bar interpolation.
                yy, xs = np.where(m[:, xx - 2 : xx + 3])
                vals = rows.setdefault(f, [])
                if len(yy) < 3:
                    continue
                y = float(yy.min() + top)
                # Pixel stroke, two independent y-tick registration errors.
                v = [
                    (a0 - z) * 100 / (a0 - a1)
                    for a0, a1, z in itertools.product(
                        (y0 - 1, y0 + 1), (y100 - 1, y100 + 1), (y - 2, y + 2)
                    )
                ]
                vals.append((max(0, min(v)), max(v)))
    # Every variant must retain color support. Unknown low ink is not zero.
    return {
        f: dict(
            variants=len(v),
            interval=([min(x[0] for x in v), max(x[1] for x in v)] if len(v) == 9 else None),
        )
        for f, v in rows.items()
    }


def compare(im):
    data = [read_panel(im, c) for c in CAL]
    selected = []
    summaries = []
    for i, m in enumerate(data):
        for f in SELECT:
            if m[f]["interval"] is None:
                raise ValueError("Yuan selected source bin lacks complete support")
            selected.append(dict(method=i + 1, frequency_hz=f, **m[f]))
        good = [(f, v["interval"]) for f, v in m.items() if v["interval"] is not None]
        peak = max(good, key=lambda z: z[1][0])
        if peak[0] != 72 or any(v[1] >= peak[1][0] for f, v in good if f != 72):
            raise ValueError("Yuan highest resolved displayed bin not distinct")
        if not m[60]["interval"][0] <= 100 <= m[60]["interval"][1]:
            raise ValueError("Yuan displayed 60Hz reference differs")
        summaries.append(
            dict(
                method=i + 1,
                expected_display_grid_bins=len(FREQS),
                fully_supported_bins=len(good),
                dominant_resolved_bin_hz=peak[0],
                dominant_interval_percent=peak[1],
            )
        )
    pairs = []
    for i, m in enumerate(data[:3]):
        for label, band in (
            ("low_below_200", tuple(f for f in FREQS if 0 < f < 200)),
            ("high_200_to_996", tuple(f for f in FREQS if 200 <= f <= 996)),
        ):
            counts = dict(lower=0, higher=0, overlap=0, unresolved=0)
            higher = []
            for f in band:
                ref = m[f]["interval"]
                p = data[3][f]["interval"]
                if ref is None or p is None:
                    counts["unresolved"] += 1
                elif p[1] < ref[0]:
                    counts["lower"] += 1
                elif p[0] > ref[1]:
                    counts["higher"] += 1
                    higher.append(f)
                else:
                    counts["overlap"] += 1
            pairs.append(
                dict(
                    method4_vs=i + 1,
                    band=label,
                    display_comparison_counts=counts,
                    method4_definitely_higher_bins_hz=higher,
                )
            )
    ratios = []
    a = data[3][72]["interval"]
    for i, m in enumerate(data[:3]):
        b = m[72]["interval"]
        ratios.append(
            dict(
                method4_vs=i + 1,
                dominant_relative_percent_interval=[100 * a[0] / b[1], 100 * a[1] / b[0]],
            )
        )
    return dict(
        selected_source_display_bins=selected,
        source_display_summaries=summaries,
        source_normalized_bin_comparisons=pairs,
        dominant_display_ratios=ratios,
    )


def audit(path):
    raw = source(path)
    return dict(
        paper_doi=DOI,
        source_pdf_sha256=PDF_SHA,
        source_pages=11,
        source_edition="accepted_manuscript",
        source_Fig13_RGB_sha256=RGB_SHA,
        source_Fig13_size=[1359, 3038],
        source_conditions=dict(
            command_speed_rpm=[400, 900],
            idq_reference_A=[0, 3],
            inductance_multiplier=1.5,
            resistance_multiplier=2,
            flux_multiplier=1.5,
        ),
        source_spectrum_units="percent of fundamental (printed axis)",
        source_grid_hz=12,
        source_raw_measurement_rows=0,
        source_fft_window_known=False,
        source_normalization_denominator_known=False,
        source_absolute_spectrum_recovered=False,
        source_THD_recovered=False,
        full_paper_acceptance=False,
        hardware_acceptance=False,
        **compare(raster(raw)),
    )


def canonical(r):
    return (json.dumps(r, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()


def publish(path, raw, verify):
    p = Path(path).absolute()
    if not p.parent.is_dir() or p.parent.resolve() != p.parent or p.is_symlink():
        raise ValueError("unlinked existing output parent required")
    if verify:
        if not p.is_file() or p.stat().st_size != len(raw) or p.read_bytes() != raw:
            raise ValueError("Yuan reviewed spectrum aggregate differs")
        return
    if p.exists():
        raise ValueError("output already exists")
    fd, name = tempfile.mkstemp(dir=p.parent, prefix=".yuan-source-", suffix=".tmp")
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

"""Kircanski Fig6–9 measured contact ramp display envelopes and port distinctions."""

import argparse
import hashlib
import itertools
import json
import math
from pathlib import Path

import numpy as np

DOI = "10.1177/027836499701600207"
PDF_SHA = "8c6b837c727dfae9ad005ba7f00b4d56cf3e84de5b38713d5d15921b99de76c6"
PDF_BYTES = 2287736
# Coordinates in PDF points (render 2 px/point). Pre-reviewed late
# time windows avoid curve labels/arrows, not chosen to minimize residual.
# x axis 0 and end, y zero and upper rated labelled tick.
CASES = {
    "fig6_stiff_slow": dict(
        page=8,
        x=(450, 477),
        xt=(112, 498, 60),
        yt=(315, 74, 12),
        channels={"input": (70, 103), "output": (205, 214), "scaled_angle": (198, 205)},
    ),
    "fig7_stiff_fast": dict(
        page=9,
        x=(430, 480),
        xt=(107, 493, 10),
        yt=(304, 98, 8),
        channels={"output": (185, 193), "scaled_angle": (172, 178)},
    ),
    "fig8_soft_slow": dict(
        page=10,
        x=(440, 480),
        xt=(105, 493, 60),
        yt=(324, 89, 25),
        channels={"input": (190, 212), "output": (232, 249), "scaled_angle": (91, 106)},
    ),
    "fig9_soft_fast": dict(
        page=11,
        x=(445, 465),
        xt=(119, 505, 7),
        yt=(305, 73, 25),
        channels={"input": (195, 207), "output": (213, 225), "scaled_angle": (109, 120)},
    ),
}


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def span(values):
    v = list(values)
    if not v or not all(math.isfinite(x) for x in v):
        raise ValueError("invalid display span")
    return [float(min(v)), float(max(v))]


def load_pages(path):
    import fitz

    p = Path(path).absolute()
    if not p.is_file() or p.resolve() != p or p.stat().st_size != PDF_BYTES:
        raise ValueError("exact unlinked Kircanski source required")
    raw = p.read_bytes()
    if sha(raw) != PDF_SHA or not raw.startswith(b"%PDF-"):
        raise ValueError("Kircanski original PDF identity differs")
    out = {}
    with fitz.open(stream=raw, filetype="pdf") as doc:
        if len(doc) != 26:
            raise ValueError("source edition differs")
        for item in CASES.values():
            page = item["page"]
            pix = doc[page].get_pixmap(matrix=fitz.Matrix(2, 2), colorspace=fitz.csGRAY)
            a = np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.height, pix.width)
            if a.shape != (1548, 1152):
                raise ValueError("source raster dimensions differ")
            out[page] = a.copy()
    return out


def centerlines(a, x, ys, threshold):
    # Reject vertically dense grid/annotation ink, no imputation.
    ans = {}
    for j in range(2 * x[0], 2 * x[1] + 1):
        yy = np.flatnonzero(a[2 * ys[0] : 2 * ys[1] + 1, j] < threshold) + 2 * ys[0]
        if 0 < len(yy) <= 8:
            ans[j] = float(np.median(yy)) / 2
    if len(ans) < 0.8 * (2 * (x[1] - x[0]) + 1):
        raise ValueError("source trace support insufficient")
    return ans


def value(y, z, top, scale):
    return (z - y) * scale / (z - top)


def value_bounds(ys, axes):
    z, top, scale = axes
    # ±2 PDF point tick and ±1 point trace location, graphical only.
    return span(
        value(y, zz, tt, scale)
        for zz, tt, y in itertools.product(
            (z - 2, z + 2), (top - 2, top + 2), (min(ys) - 1, max(ys) + 1)
        )
    )


def paired_bounds(ui, uo, axes):
    z, top, scale = axes
    diff = []
    ratios = []
    for iy, oy in zip(ui, uo, strict=True):
        for zz, tt, ii, oo in itertools.product(
            (z - 2, z + 2), (top - 2, top + 2), (iy - 1, iy + 1), (oy - 1, oy + 1)
        ):
            inp = value(ii, zz, tt, scale)
            output = value(oo, zz, tt, scale)
            if inp <= 0 or output <= 0:
                raise ValueError("positive paired torque aperture required")
            diff.append(inp - output)
            ratios.append(output / inp)
    return dict(
        reflected_input_minus_output_Nm=span(diff), output_over_reflected_input=span(ratios)
    )


def evaluate(a, item):
    result = {}
    pairs = []
    matched = []
    for th in (80, 100, 130):
        data = {k: centerlines(a, item["x"], ys, th) for k, ys in item["channels"].items()}
        for key, vals in data.items():
            bounds = value_bounds(list(vals.values()), item["yt"])
            result.setdefault(key, []).append((bounds, len(vals)))
        if "input" in data:
            keys = sorted(set(data["input"]) & set(data["output"]))
            if len(keys) < 0.8 * (2 * (item["x"][1] - item["x"][0]) + 1):
                raise ValueError("source paired trace support insufficient")
            if item["page"] in (8, 11):
                selected = [k for k in keys if 10.9 <= value(data["input"][k], *item["yt"]) <= 11.4]
                if len(selected) < 5:
                    raise ValueError("common input candidate support insufficient")
                matched.append(
                    dict(
                        input_interval=value_bounds(
                            [data["input"][k] for k in selected], item["yt"]
                        ),
                        output_interval=value_bounds(
                            [data["output"][k] for k in selected], item["yt"]
                        ),
                        columns=len(selected),
                    )
                )
            pairs.append(
                paired_bounds(
                    [data["input"][k] for k in keys], [data["output"][k] for k in keys], item["yt"]
                )
            )
    channels = {
        k: dict(
            display_interval=span(x for band, _ in v for x in band),
            accepted_columns_min=min(n for _, n in v),
        )
        for k, v in result.items()
    }
    x0, x1, t = item["xt"]
    time = span(
        (x - xx0) * t / (xx1 - xx0)
        for xx0, xx1, x in itertools.product(
            (x0 - 2, x0 + 2), (x1 - 2, x1 + 2), (item["x"][0] - 1, item["x"][1] + 1)
        )
    )
    return dict(
        time_s_interval=time,
        channels=channels,
        input_display_status="paired_visible" if pairs else "clipped_or_absent_in_late_window",
        paired={k: span(x for row in pairs for x in row[k]) for k in pairs[0]} if pairs else None,
        common_input_candidate=dict(
            input_interval=span(x for row in matched for x in row["input_interval"]),
            output_interval=span(x for row in matched for x in row["output_interval"]),
            min_columns=min(row["columns"] for row in matched),
        )
        if matched
        else None,
    )


def overlap_all(a):
    return max(x[0] for x in a) <= min(x[1] for x in a)


def build(path):
    pages = load_pages(path)
    rows = {k: evaluate(pages[v["page"]], v) for k, v in CASES.items()}
    # Source labelled motor torque already scaled by gear ratio N=50.
    # A universal late cap would have to admit both stiff plateau values
    # and observed substantially larger soft contact torques.
    outputs = {k: v["channels"]["output"]["display_interval"] for k, v in rows.items()}
    ratios = [v["paired"]["output_over_reflected_input"] for v in rows.values() if v["paired"]]
    deficits = [
        v["paired"]["reflected_input_minus_output_Nm"] for v in rows.values() if v["paired"]
    ]
    contrasts = {}
    for speed in ("slow", "fast"):
        stiff = rows[f"fig{6 if speed == 'slow' else 7}_stiff_{speed}"]["channels"]["scaled_angle"][
            "display_interval"
        ]
        soft = rows[f"fig{8 if speed == 'slow' else 9}_soft_{speed}"]["channels"]["scaled_angle"][
            "display_interval"
        ]
        require_positive = min(*stiff, *soft) > 0
        if not require_positive:
            raise ValueError("positive scaled angle intervals required")
        contrasts[speed] = [soft[0] / stiff[1], soft[1] / stiff[0]]
    return dict(
        schema="oeal.classic-kircanski-contact-ramps/1",
        doi=DOI,
        source_pdf_sha256=PDF_SHA,
        benchmark_sha256=sha(Path(__file__).read_bytes()),
        cases=rows,
        common_input_center_selection_Nm=[10.9, 11.4],
        common_input_selected_output_overlap=overlap_all(
            [
                rows[k]["common_input_candidate"]["output_interval"]
                for k in ("fig6_stiff_slow", "fig9_soft_fast")
            ]
        ),
        common_fixed_gain_overlaps=overlap_all(ratios),
        common_fixed_additive_deficit_overlaps=overlap_all(deficits),
        common_late_output_band_overlap=overlap_all(list(outputs.values())),
        stiff_slow_fast_plateaus_overlap=overlap_all(
            [outputs["fig6_stiff_slow"], outputs["fig7_stiff_fast"]]
        ),
        soft_over_stiff_scaled_angle=contrasts,
        scope=(
            "source late measured display windows, input already reflected N=50; "
            "unknown internal contact torque, no drive hardware or original dynamic model"
        ),
        scientific_acceptance=False,
        hardware_acceptance=False,
    )


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source-pdf", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    args = p.parse_args()
    data = json.dumps(build(args.source_pdf), sort_keys=True, indent=2, allow_nan=False) + "\n"
    with args.out.open("x", encoding="utf8") as f:
        f.write(data)


if __name__ == "__main__":
    main()

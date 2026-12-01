"""Digitize simulated and experimental vector curves of Tiitinen et al., ECCE 2022 Fig. 4."""

import argparse
import hashlib
import json
import math
from pathlib import Path

SOURCE = "https://acris.aalto.fi/ws/portalfiles/portal/93752434/sm_obs_vhz.pdf"
DOI = "10.1109/ECCE50734.2022.9947858"
PDF_SHA = "217d6a2885b77a3ce917b0e672a70da38d933363139456140a03508c230aa6e2"
# The source repository adds a cover page. Its metadata can vary across downloads.
PAGE_SHA = "12eb8f75be4726fc82119b0c950f192c92e8a5b554d25634ad25bde3e93641cc"
# key, line path, y=0 gridline, second labeled gridline, second label value, line color
SIM = [
    ("w_ref_pu", 18, 14, 16, 1, "blue"),
    ("w_m_pu", 19, 14, 16, 1, "red"),
    ("tau_em_pu", 42, 38, 40, 1, "blue"),
    ("tau_load_pu", 43, 38, 40, 1, "red"),
    ("i_x_pu", 66, 62, 64, 1, "blue"),
    ("i_y_pu", 67, 62, 64, 1, "red"),
    ("delta_est_deg", 92, 86, 88, 20, "blue"),
    ("delta_act_deg", 93, 86, 88, 20, "red"),
    ("flux_pu", 118, 112, 116, 1, "blue"),
    ("flux_est_pu", 119, 112, 116, 1, "red"),
]
EXP = [
    ("w_ref_pu", 144, 140, 142, 1, "blue"),
    ("w_m_pu", 145, 140, 142, 1, "red"),
    ("tau_est_pu", 168, 164, 166, 1, "blue"),
    ("i_x_pu", 190, 186, 188, 1, "blue"),
    ("i_y_pu", 191, 186, 188, 1, "red"),
    ("delta_est_deg", 216, 210, 212, 20, "blue"),
    ("flux_pu", 240, 234, 238, 1, "blue"),
    ("flux_ref_pu", 241, 234, 238, 1, "red"),
]
STEP = 0.01
GRID = [round(i * STEP, 2) for i in range(801)]


def sample_lines(vertices):
    """Keep both extrema wherever simplified paper polylines cross one timestamp repeatedly."""
    low, high = [math.inf] * len(GRID), [-math.inf] * len(GRID)
    for (x0, y0), (x1, y1) in zip(vertices[:-1], vertices[1:], strict=True):
        left = max(0, math.ceil((min(x0, x1) - 1e-12) / STEP))
        right = min(len(GRID) - 1, math.floor((max(x0, x1) + 1e-12) / STEP))
        for j in range(left, right + 1):
            if x0 == x1:
                lo, hi = sorted((y0, y1))
            else:
                w = max(0.0, min(1.0, (GRID[j] - x0) / (x1 - x0)))
                lo = hi = (1 - w) * y0 + w * y1
            low[j] = min(low[j], lo)
            high[j] = max(high[j], hi)
    return {
        "values": [
            round((a + b) / 2, 8) if a <= b else None for a, b in zip(low, high, strict=True)
        ],
        "low": [round(x, 8) if math.isfinite(x) else None for x in low],
        "high": [round(x, 8) if math.isfinite(x) else None for x in high],
    }


def extract(pdf):
    import pymupdf

    with pymupdf.open(pdf) as doc:
        page = next(
            (p for p in doc if "Fig. 4. Acceleration and deceleration" in p.get_text()), None
        )
        if page is None or (
            hashlib.sha256(pdf.read_bytes()).hexdigest() != PDF_SHA
            and hashlib.sha256(page.get_pixmap().samples).hexdigest() != PAGE_SHA
        ):
            raise ValueError("expected the Aalto edition of Figure 4")
        draws = page.get_drawings()
        page_number = page.number + 1
    panels = {}
    for group, start, curves in (("simulation", 2, SIM), ("experiment", 128, EXP)):
        x0, x8 = draws[start]["rect"].x0, draws[start + 8]["rect"].x0
        seconds_per_pt = 8 / (x8 - x0)
        for k in range(5):
            if abs((draws[start + 2 * k]["rect"].x0 - x0) * seconds_per_pt - 2 * k) > 1e-5:
                raise ValueError("time grid calibration differs")
        channels = []
        for key, idx, zero, high, high_value, color in curves:
            path = draws[idx]
            rgb = (1.0, 0.0, 0.0) if color == "red" else (0.0, 0.0, 1.0)
            if path["color"] != rgb:
                raise ValueError(f"unexpected trace color in {group} {key}")
            y0, y1 = draws[zero]["rect"].y0, draws[high]["rect"].y0
            value_per_pt = high_value / (y0 - y1)
            items = path["items"]
            coords = [items[0][1]]
            for item in items:
                if item[0] != "l" or item[1] != coords[-1]:
                    raise ValueError("expected a contiguous polyline")
                coords.append(item[2])
            vertices = [((p.x - x0) * seconds_per_pt, (y0 - p.y) * value_per_pt) for p in coords]
            if abs(vertices[0][0]) > 0.002 or abs(vertices[-1][0] - 8) > 0.002:
                raise ValueError("unexpected figure extent")
            samples = sample_lines(vertices)
            if sum(v is not None for v in samples["values"]) < 800:
                raise ValueError("missing figure support")
            channels.append(
                dict(
                    key=key,
                    unit="deg" if key.endswith("_deg") else "p.u.",
                    source_path_index=idx,
                    vertices=len(vertices),
                    color=color,
                    dashed=path["dashes"] != "[] 0",
                    half_stroke_time_s=path["width"] * seconds_per_pt / 2,
                    half_stroke_vertical=path["width"] * value_per_pt / 2,
                    y_axis=dict(zero_pt=y0, high_pt=y1, high_value=high_value),
                    **samples,
                )
            )
        panels[group] = dict(x_axis=dict(zero_pt=x0, eight_seconds_pt=x8), channels=channels)
    return dict(
        schema="oeal.p9-figure4.reference.v1",
        doi=DOI,
        url=SOURCE,
        figure=4,
        pdf_page=page_number,
        source_pdf_sha256=PDF_SHA,
        source_page_raster_sha256=PAGE_SHA,
        grid_s=GRID,
        panels=panels,
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pdf", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    args.output.write_text(
        json.dumps(extract(args.pdf), separators=(",", ":"), allow_nan=False) + "\n"
    )

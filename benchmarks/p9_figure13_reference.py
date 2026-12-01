"""Extract six published curve centerlines from Fig. 13 of Tiitinen et al. (IEMDC 2023)."""

import argparse
import hashlib
import json
from pathlib import Path

DOI = "10.1109/IEMDC55163.2023.10238938"
SOURCE = "https://research.aalto.fi/files/120767052/IEMDC_motulator_fullpaper_final.pdf"
PDF_SHA256 = "5a2cc027f0f744ca7a38c81088459315041a652e611259ee37dc5b9022322ef3"

# Drawing index, same-colored legend sample, two full-width labeled horizontal grid
# lines, value at the second grid line. All coordinates use physical PDF page 8.
TRACES = (
    ("speed", "actual rotor electrical angular speed", 50, 64, 18, 33, 0.6),
    ("torque", "electromagnetic torque", 116, 126, 88, 98, 1.0),
    ("id", "controller-frame d-axis stator current", 181, 190, 153, 163, 1.0),
    ("iq", "controller-frame q-axis stator current", 182, 194, 153, 163, 1.0),
    ("voltage", "stator voltage magnitude", 259, 266, 231, 241, 1.0),
    ("flux", "stator flux-linkage magnitude", 357, 364, 325, 335, 1.0),
)
BLUE, RED = (0.0, 0.0, 1.0), (1.0, 0.0, 0.0)


def extract(pdf):
    import pymupdf

    if hashlib.sha256(pdf.read_bytes()).hexdigest() != PDF_SHA256:
        raise ValueError("expected the pinned Aalto repository edition of the article")
    with pymupdf.open(pdf) as document:
        page = document[7]
        if "Fig. 13. Sensorless vector control of a 2.2-kW induction motor" not in page.get_text():
            raise ValueError("unexpected figure page")
        draw = page.get_drawings()
    # Full-width sequences in the left column only. Use labeled ticks 0.0 and 1.4
    # (not the right frame edge, which lies near 1.49975 s).
    x0 = draw[2]["rect"].x0
    x14 = draw[16]["rect"].x0
    x_max = draw[18]["rect"].x1
    seconds_per_pt = 1.4 / (x14 - x0)
    max_tick_error = max(
        abs((draw[2 + 2 * i]["rect"].x0 - x0) * seconds_per_pt - 0.2 * i) for i in range(8)
    )
    if max_tick_error > 1e-6:
        raise ValueError("horizontal axis calibration failed")
    channels = []
    for key, quantity, idx, legend, zero, high, ymax in TRACES:
        path = draw[idx]
        color = RED if key in ("speed", "torque", "iq") else BLUE
        if path["color"] != color or draw[legend]["color"] != color or path["dashes"] != "[] 0":
            raise ValueError(f"unexpected color or linestyle for {key}")
        y0, y1 = draw[zero]["rect"].y0, draw[high]["rect"].y0
        pu_per_pt = ymax / (y0 - y1)
        # The intermediate tick is printed at 0.2 p.u. for speed, 0.5 otherwise.
        mid_pu = (y0 - draw[zero + 5]["rect"].y0) * pu_per_pt
        if abs(mid_pu - (0.2 if key == "speed" else 0.5)) > 2e-6:
            raise ValueError("vertical axis calibration failed")
        pts = [path["items"][0][1]]
        for item in path["items"]:
            if item[0] != "l" or item[1] != pts[-1] or item[2].x < pts[-1].x:
                raise ValueError("expected a contiguous, time-monotone polyline")
            pts.append(item[2])
        if abs(pts[0].x - x0) > 1e-5 or pts[-1].x < x_max - 1e-5:
            raise ValueError("unexpected reference extent")
        time, values = [], []
        for k, p in enumerate(pts):
            x, y = p.x, p.y
            if x > x_max:
                prev = pts[k - 1]
                y = prev.y + (x_max - prev.x) * (p.y - prev.y) / (x - prev.x)
                x = x_max
            time.append(round((x - x0) * seconds_per_pt, 9))
            values.append(round((y0 - y) * pu_per_pt, 9))
            if x >= x_max:
                break
        channels.append(
            dict(
                key=key,
                quantity=quantity,
                unit="p.u.",
                time_s=time,
                values_pu=values,
                path_index=idx,
                legend_path_index=legend,
                stroke_pt=path["width"],
                half_stroke_pu=path["width"] * pu_per_pt / 2,
                half_stroke_time_s=path["width"] * seconds_per_pt / 2,
                axis=dict(zero_pt=y0, high_pt=y1, high_pu=ymax),
            )
        )
    return dict(
        schema="oeal.p9-figure13.vector.v1",
        doi=DOI,
        source_url=SOURCE,
        pdf_sha256=PDF_SHA256,
        pdf_page=8,
        figure=13,
        source_kind="published simulation figure",
        x_axis=dict(
            zero_pt=x0, tick_1p4_pt=x14, clip_end_pt=x_max, max_tick_error_s=max_tick_error
        ),
        channels=channels,
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pdf", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    args.output.write_text(
        json.dumps(extract(args.pdf), allow_nan=False, separators=(",", ":")) + "\n"
    )

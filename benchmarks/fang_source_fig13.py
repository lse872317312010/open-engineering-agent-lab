"""Fang Fig13 actual display vs existing MFCC conditional native controller."""

import argparse
import hashlib
import itertools
import json
import subprocess
import tempfile
from pathlib import Path

import numpy as np

from benchmarks import ab4_fang

SHA = "99947b7365d43dd235a6b51851acd031b167ff2a7843716eeda329625149ebaf"
# Fig13 upper and lower two-panel raster. x axis start/end, y axis top/bottom,
# top/bottom units, legend x exclusion. The excluded columns avoid legend swatches.
CASES = (
    ("p3_L20", 2, (203, 812, 68, 382, 0.5, -0.1), (500, 581)),
    ("p1_L20", 2, (987, 1595, 68, 382, 0.5, -0.1), (1283, 1365)),
    ("p3_L25", 3, (203, 812, 17, 332, 0.75, -0.25), (500, 581)),
    ("p1_L25", 3, (987, 1596, 18, 331, 0.5, -0.1), (1283, 1365)),
)


def source_images(pdf):
    if hashlib.sha256(Path(pdf).read_bytes()).hexdigest() != SHA:
        raise ValueError("wrong original Fang PDF")
    from PIL import Image

    with tempfile.TemporaryDirectory() as tmp:
        prefix = Path(tmp) / "fig"
        subprocess.run(
            ["pdfimages", "-f", "14", "-l", "14", "-png", str(pdf), str(prefix)],
            check=True,
            capture_output=True,
        )
        imgs = {
            i: np.asarray(Image.open(f"{prefix}-{i:03}.png").convert("RGB")).astype(np.int16)
            for i in (2, 3)
        }
    if any(a.shape != (565, 1641, 3) for a in imgs.values()):
        raise ValueError("source raster identity differs")
    return imgs


def read_rows(img, cal, exclude, offset=0):
    x0, x5, yt, yb, vtop, vbottom = cal
    rows = []
    # Nominal reference step at 1 ms, 0.1 ms plotted sample plateaus; calibrate axis.
    for j in range(40):
        t = 1.0 + (j + 0.5) * 0.1
        x = round(x0 + (x5 - x0) * t / 5) + offset
        if exclude[0] - 3 <= x <= exclude[1] + 3:
            continue
        band = img[yt + 3 : yb - 3, x - 2 : x + 3, :]
        red, green, blue = band.transpose(2, 0, 1)
        y = (
            np.flatnonzero(np.sum((blue > 150) & (blue - np.maximum(red, green) > 70), axis=1) >= 2)
            + yt
            + 3
        )
        if not len(y):
            continue
        # A wide vertical stroke remains in the envelope; no branch assignment.
        values = [
            vtop + (vbottom - vtop) * (yy - top) / (bottom - top)
            for yy, top, bottom in itertools.product(
                (float(min(y)) - 2, float(max(y)) + 2), (yt - 1, yt + 1), (yb - 1, yb + 1)
            )
        ]
        rows.append(
            dict(
                tick=j,
                source_time_center_ms=(x - x0) * 5 / (x5 - x0),
                source_current_interval_A=[min(values), max(values)],
                transition_or_multistroke=bool(max(y) - min(y) > 24),
            )
        )
    return rows


def audit(pdf):
    imgs = source_images(pdf)
    metrics, traces = ab4_fang.run()
    cases = []
    for name, index, cal, exclude in CASES:
        rows = read_rows(imgs[index], cal, exclude)
        native = metrics[name]
        if len(rows) < 15:
            raise ValueError("insufficient source visible plateau support")

        def compare(rr, trace=traces[name], step=native["step"]):
            for a in rr:
                j = a["tick"]
                value = float(trace[step + j]["iq_a"])
                lo, hi = a["source_current_interval_A"]
                a.update(native_current_A=value, interval_match=lo <= value <= hi)
            tt = [a for a in rr if a["tick"] >= 30]
            guaranteed = max(
                max(
                    0.2 - a["source_current_interval_A"][1],
                    a["source_current_interval_A"][0] - 0.2,
                    0,
                )
                for a in tt
            )
            return dict(
                columns=len(rr),
                matching_columns=sum(a["interval_match"] for a in rr),
                source_tail_guaranteed_excursion_A=guaranteed,
                native_tail_same_ticks_peak_error_A=max(
                    abs(a["native_current_A"] - 0.2) for a in tt
                ),
            )

        main = compare(rows)
        alternatives = []
        for shift in (-3, 3):
            alt = read_rows(imgs[index], cal, exclude, offset=shift)
            alternatives.append(dict(shift_px=shift, **compare(alt)))
        tail = [a for a in rows if a["tick"] >= 30]

        def extrema(rr):
            lower = [a["source_current_interval_A"][0] for a in rr]
            upper = [a["source_current_interval_A"][1] for a in rr]
            return [min(lower), min(upper)], [max(lower), max(upper)]

        low, peak = extrema(rows)
        tail_low, tail_high = extrema(tail)
        cases.append(
            dict(
                case=name,
                rows=rows,
                source_visible_peak_box_A=peak,
                source_visible_min_box_A=low,
                source_tail_low_box_A=tail_low,
                source_tail_high_box_A=tail_high,
                native_peak_A=float(native["peak_a"]),
                native_tail_peak_error_A=float(native["tail_peak_error_a"]),
                native_physical_radius=float(native["physical_radius"]),
                source_eq14_radius=float(native["eq14_radius"]),
                native_independent_gap_A=float(native["closed_gap_a"]),
                phase_sensitivity=alternatives,
                **main,
            )
        )
    return dict(
        doi="10.3390/en17112649",
        source_sha256=SHA,
        cases=cases,
        source="Fig13 original experimental displays Table2, existing ab4 Fang conditional native",
        original_scientific_acceptance=False,
        hardware_acceptance=False,
    )


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--pdf", type=Path, required=True)
    p.add_argument("--output", type=Path, required=True)
    a = p.parse_args()
    a.output.write_text(json.dumps(audit(a.pdf), indent=2, sort_keys=True, allow_nan=False) + "\n")


if __name__ == "__main__":
    main()

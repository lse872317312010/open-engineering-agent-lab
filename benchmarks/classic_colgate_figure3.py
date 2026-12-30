"""Colgate/Brown Fig3 source oscillation display; conditional held sinusoid, no hardware."""

import argparse
import hashlib
import json
import math
import os
import subprocess
import tempfile
from pathlib import Path

import numpy as np

SHA = "7d49a321b762d768ce32530d3a62813fcbbdb9b18e31ae7631dbcf0d050c0ee2"
DOI = "10.1109/ROBOT.1994.351077"
ROOT = Path(__file__).resolve().parents[1]
CORE_SHA = "093bd7a0374a262343661903f5908a4833d64a8906ba0d7c24ae35df684cbcae"
# Reviewed disjoint extremum window centers in crop of exact 300dpi p4.
# Late extrema; first 2 peaks + trough define period/center/amp only.
PEAK_WINDOWS = (408, 454, 502, 550, 597, 645)
TROUGH_WINDOWS = (431, 478, 524, 572, 621)
STABLE = ((408, 166), (454, 162), (502, 155), (550, 154), (597, 152), (645, 152))


def guard(pdf):
    p = Path(pdf)
    if p.resolve() != p.absolute() or not p.is_file() or p.stat().st_size != 65606:
        raise ValueError("wrong Colgate/Brown PDF")
    if hashlib.sha256(p.read_bytes()).hexdigest() != SHA:
        raise ValueError("wrong Colgate/Brown PDF")


def core_guard():
    p = ROOT / "src/oeal/multiphysics.py"
    if p.resolve() != p or hashlib.sha256(p.read_bytes()).hexdigest() != CORE_SHA:
        raise ValueError("reviewed native core differs")


def read_point(im, x, y):
    # Anchors x18–668 = 0–1s; y10–470 = 0.1…-0.15 rad.
    if np.count_nonzero(im[y - 3 : y + 4, x - 3 : x + 4] < 150) < 2:
        raise ValueError("reviewed source ink not visible")

    def t(q):
        return (q - 18) / 650

    def a(q):
        return 0.1 - 0.25 * (q - 10) / 460

    return dict(
        time_s=t(x),
        time_box_s=[t(x - 3), t(x + 3)],
        position_rad=a(y),
        position_box_rad=[a(y + 3), a(y - 3)],
    )


def read_extremum(im, x, kind):
    """Find the true local trace top/bottom in a declared branch-specific window."""
    if kind not in ("peak", "trough"):
        raise ValueError("unrecognized source extremum")
    y0, y1 = (85, 145) if kind == "peak" else (205, 280)
    top = kind == "peak"
    op = np.min if top else np.max
    positions = []
    for threshold in (80, 150, 200):
        yy, xx = np.nonzero(im[y0:y1, x - 10 : x + 11] < threshold)
        if not len(yy):
            raise ValueError("missing extremum ink")
        yy = yy + y0
        xx = xx + x - 10
        extreme = int(op(yy))
        plateau = xx[yy == extreme]
        left, right = int(np.min(plateau)), int(np.max(plateau))
        if left <= x - 7 or right >= x + 7:
            raise ValueError("extremum touches search boundary")
        # A dark pixel on a monotone side slope cannot pass. Require both
        # flanks to recede in the correct direction, away from the plateau.
        flank_l, flank_r = yy[xx <= left - 4], yy[xx >= right + 4]
        if not len(flank_l) or not len(flank_r):
            raise ValueError("both extremum flanks must be visible")
        margins = [
            int(op(f)) - extreme if top else extreme - int(op(f)) for f in (flank_l, flank_r)
        ]
        if min(margins) < 2:
            raise ValueError("source flank does not establish a local extremum")
        positions.append((int(math.floor((left + right) / 2 + 0.5)), extreme, left, right))
    cx, cy, _, _ = positions[1]
    if any(
        abs(a - cx) > 3 or abs(b - cy) > 3 or left_edge < cx - 3 or right_edge > cx + 3
        for a, b, left_edge, right_edge in positions
    ):
        raise ValueError("threshold extremum beyond reviewed graphical box")
    return dict(
        read_point(im, cx, cy),
        extremum_row_px=cy,
        extremum_column_px=cx,
        threshold_extremum_rows_px=[a[1] for a in positions],
    )


def source(pdf):
    guard(pdf)
    from PIL import Image

    with tempfile.TemporaryDirectory() as td:
        out = str(Path(td) / "fig")
        subprocess.run(
            ["pdftoppm", "-f", "4", "-l", "4", "-r", "300", "-png", str(pdf), out],
            check=True,
            capture_output=True,
        )
        im = np.asarray(Image.open(out + "-4.png").convert("L"))[780:1270, 1470:2150]
        return (
            [read_extremum(im, x, "peak") for x in PEAK_WINDOWS],
            [read_extremum(im, x, "trough") for x in TROUGH_WINDOWS],
            [read_point(im, x, y) for x, y in STABLE],
        )


def native(center, amp, period, dt=0.001):
    from oeal.multiphysics import rk4

    w = math.tau / period
    x = np.array([center + amp, 0.0])
    maxerr = 0.0

    def rhs(t, s):
        return np.array([s[1], -w * w * (s[0] - center)])

    for i in range(round(0.4 / dt)):
        x = rk4(rhs, i * dt, x, dt)
        t = (i + 1) * dt
        maxerr = max(maxerr, abs(x[0] - (center + amp * math.cos(w * t))))
    return dict(steps=round(0.4 / dt), step_s=dt, position_error_rad=maxerr)


def report(pdf):
    core_guard()
    p, q, s = source(pdf)
    period = p[1]["time_s"] - p[0]["time_s"]
    center = (p[0]["position_rad"] + q[0]["position_rad"]) / 2
    amp = (p[0]["position_rad"] - q[0]["position_rad"]) / 2
    # Fixed undamped harmonic reference inferred from initial source display;
    # this is not actual virtual-wall system identification.
    for i, a in enumerate(p):
        a["calibration"] = i < 2
        a["predicted_time_s"] = p[0]["time_s"] + i * period
        a["predicted_position_rad"] = center + amp
    for i, a in enumerate(q):
        a["calibration"] = i == 0
        a["predicted_time_s"] = p[0]["time_s"] + (i + 0.5) * period
        a["predicted_position_rad"] = center - amp
    for a in p + q:
        a["time_center_in_box"] = a["time_box_s"][0] <= a["predicted_time_s"] <= a["time_box_s"][1]
        a["position_center_in_box"] = (
            a["position_box_rad"][0] <= a["predicted_position_rad"] <= a["position_box_rad"][1]
        )
    held = [a for a in p + q if not a["calibration"]]
    # Source sign wall crossing: each late maximum positive and minimum negative.
    # A permanently engaged one-sided wall assumption cannot cover these samples.
    return dict(
        doi=DOI,
        source_sha256=SHA,
        core_sha256=CORE_SHA,
        peak_rows=p,
        trough_rows=q,
        stable_rows=s,
        calibrated_period_s=period,
        calibrated_frequency_Hz=1 / period,
        held_successive_peak_periods_s=[
            p[i]["time_s"] - p[i - 1]["time_s"] for i in range(2, len(p))
        ],
        source_graph_pixel_rad=0.25 / 460,
        source_encoder_quantum_rad=[math.tau / 8000, math.tau / 900000],
        source_candidate_samples_per_calibrated_cycle=[period * 100, period * 1000],
        calibrated_center_rad=center,
        calibrated_amplitude_rad=amp,
        held_time_matches=sum(a["time_center_in_box"] for a in held),
        held_position_matches=sum(a["position_center_in_box"] for a in held),
        held_count=len(held),
        positive_peak_count=sum(a["position_box_rad"][0] > 0 for a in p),
        negative_trough_count=sum(a["position_box_rad"][1] < 0 for a in q),
        stable_positive_count=sum(a["position_box_rad"][0] > 0 for a in s),
        native=[native(center, amp, period, dt) for dt in (0.001, 0.0005)],
        original_scientific_acceptance=False,
        hardware_acceptance=False,
    )


def publish(pdf, out):
    out = Path(out).absolute()
    if out.resolve() != out or out.exists() or out.is_symlink():
        raise FileExistsError("fresh unlinked output required")
    data = json.dumps(report(pdf), sort_keys=True, indent=2, allow_nan=False) + "\n"
    tmp = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w", encoding="utf-8", dir=out.parent, prefix=".colgate-fig3-", delete=False
        ) as f:
            tmp = Path(f.name)
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
        os.link(tmp, out)
    finally:
        if tmp is not None:
            tmp.unlink(missing_ok=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pdf", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    a = parser.parse_args()
    publish(a.pdf, a.output)


if __name__ == "__main__":
    main()

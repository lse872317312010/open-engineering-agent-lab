"""Xiang et al. dual encoder speed displays, clocks and source elastic plant."""

import argparse
import hashlib
import json
import math
import subprocess
import tempfile
from pathlib import Path

from benchmarks.track_e.joint import ideal_joint
from oeal.multiphysics import joint_rhs, rk4

DOI = "10.3390/app15052548"
PDF_SHA = "2799b27617e29d88c50a7c86d107fc6dc8b44cbe13f1149e2d521cc7d8af0d10"
PDF_BYTES = 4471704
URL = (
    "https://mdpi-res.com/d_attachment/applsci/applsci-15-02548/article_deploy/applsci-15-02548.pdf"
)
JM, JL, KS = 2.46e-4, 1.15e-3, 394.0
DT = 1e-4

# Page 15 240dpi plotted axis locations, fixed from visible source.
# Fig11a red=reducer, blue=motor; Fig11b explicitly reverses these mappings.
PLOTS = (
    ("single", 330, 957, 433, 897, "red", "blue"),
    ("dual", 1085, 1715, 433, 897, "blue", "red"),
)


def source_guard(pdf):
    p = Path(pdf)
    if p.resolve() != p.absolute() or not p.is_file() or p.stat().st_size != PDF_BYTES:
        raise ValueError("wrong Xiang PDF")
    if hashlib.sha256(p.read_bytes()).hexdigest() != PDF_SHA:
        raise ValueError("wrong Xiang PDF")


def graph_ranges(img, left, right, top, bottom, color):
    """Visual envelope at shared source columns, no filling missing color."""
    x0, x1 = left + 8, right - 8
    offset = (top + bottom) / 2
    scale = 100 / (bottom - top)
    ink = {}
    for x in range(x0 - 3, x1 + 4):
        ys = []
        for y in range(int(offset) - 40, int(offset) + 41):
            r, g, b = img.getpixel((x, y))
            if (color == "red" and r > g + 60 and r > b + 60) or (
                color == "blue" and b > r + 60 and b > g + 60
            ):
                ys.append(y)
        if ys:
            ink[x] = (min(ys), max(ys))
    centers, lower, upper = [], [], []
    for x in range(x0, x1 + 1):
        if x not in ink:
            continue
        lo, hi = ink[x]
        adjacent = [ink[q] for q in range(x - 2, x + 3) if q in ink]
        centers.append((offset - (lo + hi) / 2) * scale)
        vals = [
            550 - 100 * (y - (top + a)) / ((bottom + b) - (top + a)) - 500
            for y in (min(v[0] for v in adjacent) - 1.5, max(v[1] for v in adjacent) + 1.5)
            for a in (-1, 1)
            for b in (-1, 1)
        ]
        a, b = min(vals), max(vals)
        lower.append(0.0 if a <= 0 <= b else min(abs(a), abs(b)))
        upper.append(max(abs(a), abs(b)))
    if len(centers) < 0.9 * (x1 - x0 + 1):
        raise ValueError("insufficient visible color support")

    def rms(v):
        return math.sqrt(sum(x * x for x in v) / len(v))

    return dict(
        points=len(centers),
        requested=x1 - x0 + 1,
        rms_center_rpm=rms(centers),
        rms_box_rpm=[rms(lower), rms(upper)],
        peak_abs_center_rpm=max(map(abs, centers)),
        peak_abs_box_rpm=[max(lower), max(upper)],
        center_span_rpm=[min(centers), max(centers)],
    )


def graph(pdf):
    source_guard(pdf)
    from PIL import Image

    with tempfile.TemporaryDirectory() as td:
        out = str(Path(td) / "figure")
        subprocess.run(
            ["pdftoppm", "-f", "15", "-l", "15", "-r", "240", "-png", str(pdf), out],
            check=True,
            capture_output=True,
        )
        img = Image.open(out + "-15.png").convert("RGB")
        rows = []
        for mode, left, right, top, bottom, load, motor in PLOTS:
            rows.append(
                dict(
                    mode=mode,
                    reducer_color=load,
                    motor_color=motor,
                    reducer=graph_ranges(img, left, right, top, bottom, load),
                    motor=graph_ranges(img, left, right, top, bottom, motor),
                )
            )
        return rows


def native_clock(dt=DT):
    """Shared-coordinate free elastic response, not source servo identification."""
    m, j = ideal_joint(JM, JL, KS)
    w = math.sqrt(KS * (1 / JM + 1 / JL))
    # Unit relative velocity perturbation; zero center-of-inertia momentum.
    initial = [0.0, JL / (JM + JL), 0.0, -JM / (JM + JL)]
    x = initial
    max_error = 0.0
    max_skew = 0.0
    # Inertia weighted mode zero at simultaneous snapshots, not source tuning.
    k = JM / (JM + JL)
    skew = 12.8e-6
    for n in range(round(0.1 / dt)):
        x = rk4(lambda t, s: joint_rhs(s, m, j, 0.0, 0.0), n * dt, x, dt)
        t = (n + 1) * dt
        c, s = math.cos(w * t), math.sin(w * t)
        expected = [initial[1] * s / w, initial[1] * c, initial[3] * s / w, initial[3] * c]
        max_error = max(max_error, max(abs(a - b) for a, b in zip(x, expected, strict=True)))
        old = initial[3] * math.cos(w * (t - skew))
        max_skew = max(max_skew, abs(k * expected[1] + (1 - k) * old))
    h = 2 * k * initial[1] * abs(math.sin(w * skew / 2))
    return dict(
        native_steps=round(0.1 / dt),
        step_s=dt,
        frequency_Hz=w / (2 * math.pi),
        antiresonance_Hz=math.sqrt(KS / JL) / (2 * math.pi),
        native_max_error=max_error,
        equal_time_blend=0.0,
        inertia_weight_motor=k,
        skew_12p8us_max_observed=max_skew,
        skew_12p8us_exact_envelope=h,
        skew_3p2us_exact_envelope=2 * k * initial[1] * abs(math.sin(w * 3.2e-6 / 2)),
    )


def report(pdf):
    rows = graph(pdf)
    s, d = [r["reducer"] for r in rows]
    return dict(
        doi=DOI,
        source_sha256=PDF_SHA,
        source_url=URL,
        source_fig11=rows,
        native_clock=native_clock(),
        native_clock_fine=native_clock(DT / 2),
        wrong_same_red_color_reduction_percent=100
        * (1 - rows[1]["motor"]["rms_center_rpm"] / s["rms_center_rpm"]),
        sampling=dict(
            frame_bits=32,
            clock_Hz=2500000,
            serial_two_us=25.6,
            serial_remaining_us=74.4,
            serial_two_10MHz_us=6.4,
            serial_remaining_10MHz_us=93.6,
        ),
        reducer_rms_center_reduction_percent=100 * (1 - d["rms_center_rpm"] / s["rms_center_rpm"]),
        reducer_rms_box_reduction_percent=[
            100 * (1 - d["rms_box_rpm"][1] / s["rms_box_rpm"][0])
            if s["rms_box_rpm"][0] > 0
            else None,
            100 * (1 - d["rms_box_rpm"][0] / s["rms_box_rpm"][1]),
        ],
        source_total_Kt_unit_unresolved=True,
        original_scientific_acceptance=False,
        hardware_acceptance=False,
    )


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--pdf", required=True, type=Path)
    p.add_argument("--output", required=True, type=Path)
    a = p.parse_args()
    a.output.write_text(json.dumps(report(a.pdf), sort_keys=True, indent=2, allow_nan=False) + "\n")


if __name__ == "__main__":
    main()

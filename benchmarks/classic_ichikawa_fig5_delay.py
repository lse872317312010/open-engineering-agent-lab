"""Source-scoped Fig5 speed/angle common-delay consistency, not observer reproduction."""

import argparse
import hashlib
import itertools
import json
import os
import subprocess
import tempfile
from pathlib import Path

import numpy as np

from oeal.multiphysics import rk4

PDF_SHA = "3663a8ca10c4205bcb190a5ce27801d8eaab63f96e0fc63b595a482e44ebd998"
CORE_SHA = "093bd7a0374a262343661903f5908a4833d64a8906ba0d7c24ae35df684cbcae"
DOI = "10.1109/TIE.2006.870875"
ROOT = Path(__file__).resolve().parents[1]
CLOCK = 0.0002
POLE_PAIRS = 2
# 300dpi PDF p7 crop (180,970,1060,1580), relative pixel coordinates.
WINDOWS = (
    ("low_train", 230, 255, 0),
    ("rise", 365, 399, 250),
    ("high_first", 440, 470, 0),
    ("high_second", 550, 590, 0),
    ("fall", 628, 655, -250),
    ("low_held", 700, 735, 0),
)
GRID = (158, 223, 287, 351, 417, 481, 545, 610, 674, 739, 803)


def digest(path):
    p = Path(path).absolute()
    if p.resolve() != p or not p.is_file():
        raise ValueError("exact unlinked file required")
    return hashlib.sha256(p.read_bytes()).hexdigest()


def box(lo, hi, zero, plus, unit):
    # ±2px independent source ink and axis tick uncertainty.
    vals = [
        (z - y) * unit / (z - p)
        for z, p, y in itertools.product(
            (zero - 2, zero + 2), (plus - 2, plus + 2), (lo - 2, hi + 2)
        )
    ]
    return [min(vals), max(vals)]


def overlap(a, b):
    return max(a[0], b[0]) <= min(a[1], b[1])


def source_windows(pdf):
    p = Path(pdf).absolute()
    if digest(p) != PDF_SHA or p.stat().st_size != 274133:
        raise ValueError("exact Ichikawa institutional source required")
    from PIL import Image

    with tempfile.TemporaryDirectory() as temp:
        prefix = str(Path(temp) / "p")
        subprocess.run(
            ["pdftoppm", "-f", "7", "-l", "7", "-r", "300", "-png", str(p), prefix],
            check=True,
            capture_output=True,
        )
        with Image.open(prefix + "-07.png") as im:
            im = im.convert("L").crop((180, 970, 1060, 1580))
        rows = []
        for name, x0, x1, slope in WINDOWS:
            xs = [x for x in range(x0, x1 + 1) if min(abs(x - g) for g in GRID) > 3]
            rec = dict(window=name, x_pixel=[x0, x1], nominal_slope_rpm_s=slope)
            for key, yl, yh, zero, plus, unit in (
                ("speed_error_rpm", 413, 450, 430, 367, 100),
                ("electrical_angle_error_deg", 463, 510, 500, 430, 20),
            ):
                ink = []
                support = 0
                for x in xs:
                    y = [y for y in range(yl, yh + 1) if im.getpixel((x, y)) < 100]
                    if y:
                        support += 1
                        ink.extend(y)
                if support != len(xs) or not ink or min(ink) <= yl or max(ink) >= yh:
                    raise ValueError("source trace support or crop clipping differs")
                rec[key] = box(min(ink), max(ink), zero, plus, unit)
                rec[key + "_pixel_extrema"] = [min(ink), max(ink)]
                rec[key + "_columns"] = support
            # Nominal measured speed on source displayed command/ramp, not raw samples.
            if name == "rise":
                v = [500 + (x - 351) * 500 / 66 for x in (x0, x1)]
            elif name == "fall":
                v = [1000 - (x - 610) * 500 / 64 for x in (x0, x1)]
            else:
                v = [1000 if name.startswith("high") else 500] * 2
            rec["conditional_speed_rpm"] = [min(v), max(v)]
            rows.append(rec)
        # Separate plateau traces illustrate 200 rpm vertical drawing offset.
        offsets = []
        for name, x0, x1, y in (("500rpm", 230, 255, 269), ("1000rpm", 440, 470, 108)):
            sep = []
            for x in range(x0, x1 + 1):
                values = [
                    [z for z in range(center - 8, center + 9) if im.getpixel((x, z)) < 100]
                    for center in (y, y + 64)
                ]
                if all(values):
                    sep.append(sum(values[1]) / len(values[1]) - sum(values[0]) / len(values[0]))
            if len(sep) < 0.8 * (x1 - x0 + 1):
                raise ValueError("source measured/estimated plateau support differs")
            offsets.append(
                dict(
                    window=name,
                    pixel_difference=[min(sep), max(sep)],
                    nominal_drawing_offset_rpm=200,
                )
            )
        return rows, offsets


def local_native(speed, slope, ticks, scale):
    # Start at t=-delay with the prescribed ramp; integrate to t=0.
    tau = CLOCK * ticks
    dt = CLOCK / scale
    x = np.array([0.0, speed - slope * tau])
    for i in range(ticks * scale):
        x = rk4(lambda _t, v: np.array([6 * POLE_PAIRS * v[1], slope]), i * dt, x, dt)
    independent = 6 * POLE_PAIRS * (speed * tau - slope * tau * tau / 2)
    return float(x[0]), abs(float(x[0]) - independent), abs(float(x[1]) - speed)


def run(pdf):
    if digest(ROOT / "src/oeal/multiphysics.py") != CORE_SHA:
        raise ValueError("native core pin differs")
    rows, offsets = source_windows(pdf)
    cases = []
    err = speed_err = 0.0
    steps = 0
    for ticks in (0, 1, 3, 5, 10, 25, 50):
        tau = ticks * CLOCK
        values = []
        for row in rows:
            slope = row["nominal_slope_rpm_s"]
            vs = row["conditional_speed_rpm"]
            a = []
            for speed in vs:
                for scale in (1, 2):
                    native, e, ev = local_native(speed, slope, ticks, scale)
                    err = max(err, e)
                    speed_err = max(speed_err, ev)
                    steps += ticks * scale
                a.append(native)
            values.append([min(a), max(a)])
        for sign in (-1, 1):
            angle = [sorted(sign * x for x in a) for a in values]
            train = rows[0]["electrical_angle_error_deg"]
            # One plateau calibrates a possible constant angular bias; hold the remaining five.
            bias = [train[0] - angle[0][1], train[1] - angle[0][0]]
            checks = []
            for row, a in zip(rows, angle, strict=True):
                speed = sign * row["nominal_slope_rpm_s"] * tau
                b = [a[0] + bias[0], a[1] + bias[1]]
                checks.append(
                    dict(
                        window=row["window"],
                        speed_error_rpm=speed,
                        speed_overlap=overlap([speed, speed], row["speed_error_rpm"]),
                        uncompensated_angle_deg=a,
                        uncompensated_angle_overlap=overlap(a, row["electrical_angle_error_deg"]),
                        calibrated_angle_deg=b,
                        calibrated_angle_overlap=overlap(b, row["electrical_angle_error_deg"]),
                    )
                )
            admissible = [
                [
                    row["electrical_angle_error_deg"][0] - a[1],
                    row["electrical_angle_error_deg"][1] - a[0],
                ]
                for row, a in zip(rows, angle, strict=True)
            ]
            joint = [max(a[0] for a in admissible), min(a[1] for a in admissible)]
            cases.append(
                dict(
                    delay_ticks=ticks,
                    delay_s=tau,
                    sign=sign,
                    train_bias_deg=bias,
                    common_bias_all_windows_deg=joint if joint[0] <= joint[1] else None,
                    checks=checks,
                )
            )
    low = rows[0]["electrical_angle_error_deg"]
    high = rows[2]["electrical_angle_error_deg"]
    delta = [high[0] - low[1], high[1] - low[0]]
    return dict(
        doi=DOI,
        source_pdf_sha256=PDF_SHA,
        core_sha256=CORE_SHA,
        benchmark_sha256=digest(__file__),
        source_pole_pairs=POLE_PAIRS,
        source_sampling_period_s=CLOCK,
        source_switching_frequency_hz=5000,
        source_ramp_nominal_slope_rpm_s=250,
        source_error_sign_unknown=True,
        source_delay_s=None,
        source_observer_implementation_reproduced=False,
        source_native_data_available=False,
        source_display_offset=offsets,
        rows=rows,
        cases=cases,
        nominal_plateau_angle_difference_deg=delta,
        nominal_common_delay_upper_s_with_constant_bias=max(abs(x) for x in delta)
        / (6 * POLE_PAIRS * 500),
        native_steps=steps,
        wrong_ignore_display_offset_rpm=200,
        wrong_offset_speed_overlap_count=sum(
            overlap([200, 200], r["speed_error_rpm"]) for r in rows
        ),
        native_independent_angle_error_deg=err,
        native_independent_speed_error_rpm=speed_err,
        scientific_acceptance=False,
        hardware_acceptance=False,
    )


def write_fresh(path, result):
    p = Path(path).absolute()
    if p.exists() or p.is_symlink() or p.parent.resolve() != p.parent:
        raise ValueError("fresh unlinked output required")
    f = None
    try:
        with tempfile.NamedTemporaryFile(dir=p.parent, delete=False) as h:
            f = Path(h.name)
            h.write((json.dumps(result, sort_keys=True, indent=2, allow_nan=False) + "\n").encode())
            h.flush()
            os.fsync(h.fileno())
        os.link(f, p)
    finally:
        if f is not None:
            f.unlink()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pdf", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    if Path(args.output).exists() or Path(args.output).is_symlink():
        raise ValueError("fresh output required")
    write_fresh(args.output, run(args.pdf))


if __name__ == "__main__":
    main()

"""Jansen Fig13 low/zero-speed source display kinematic consistency diagnostic."""

import argparse
import hashlib
import json
import math
import os
import subprocess
import tempfile
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
PDF_SHA = "a65b45673db477028f89ed7462e42df3d7ab91af99f7b11b8cab1fab580f0c34"
CORE_SHA = "093bd7a0374a262343661903f5908a4833d64a8906ba0d7c24ae35df684cbcae"
# Pre-reviewed wrap-free windows at PDFp7 300dpi crop (350,980)-(1300,2120).
# Train ONLY measured late window. All holdout windows temporally disjoint
# from training and evaluated both measured and estimated channels.
TRAIN = (855, 870)
HELD = (
    (290, 335),
    (380, 445),
    (466, 490),
    (558, 565),
    (600, 620),
    (650, 705),
    (730, 780),
    (815, 830),
)
# Per-column linear axis skew endpoints x191..890 measured from printed lines.
AXES = ((81.0, 83.5), (326.5, 328.5), (571.5, 572.5), (814.5, 817.5), (1059.5, 1062.5))
DT = 2 / 709


def guard(pdf):
    p = Path(pdf)
    if p.resolve() != p.absolute() or not p.is_file() or p.stat().st_size != 806131:
        raise ValueError("wrong Jansen PDF")
    if hashlib.sha256(p.read_bytes()).hexdigest() != PDF_SHA:
        raise ValueError("wrong Jansen PDF")
    core = ROOT / "src/oeal/multiphysics.py"
    if core.resolve() != core or hashlib.sha256(core.read_bytes()).hexdigest() != CORE_SHA:
        raise ValueError("reviewed native core differs")


def axis(i, x):
    a, b = AXES[i]
    return a + (b - a) * (x - 191) / 699


def ordinate(y, x, panel):
    top, bottom = axis(panel, x), axis(panel + 1, x)
    return (
        (bottom - y) / (bottom - top) * math.tau
        if panel < 2
        else 0.1 - 0.2 * (y - top) / (bottom - top)
    )


def component(im):
    """Exact 8-connected binary source ink; thresholded grid dots disconnected."""
    from scipy.ndimage import label

    lab, n = label(im < 130, structure=np.ones((3, 3), int))
    counts = np.bincount(lab.ravel())
    counts[0] = 0
    ids = [k for k in range(1, n + 1) if np.any(lab[:, 0] == k) and np.any(lab[:, -1] == k)]
    if len(ids) != 1:
        raise ValueError("source trace not uniquely connected across selected window")
    if ids[0] != int(np.argmax(counts)):
        raise ValueError("source trace not largest connected component")
    return lab == ids[0]


def column_box(mask, x, x0, y0, panel):
    ys = np.flatnonzero(mask[:, x - x0]) + y0
    if not len(ys) or max(ys) - min(ys) > (20 if panel >= 2 else 36):
        raise ValueError("source trace column absent or ambiguous")
    return [ordinate(int(max(ys)) + 2, x, panel), ordinate(int(min(ys)) - 2, x, panel)], ordinate(
        float(np.median(ys)), x, panel
    )


def speed_trace(im, panel):
    y0, y1 = (576, 812) if panel == 2 else (820, 1056)
    mask = component(im[y0:y1, 191:891])
    return {x: column_box(mask, x, 191, y0, panel) for x in range(191, 891)}


def trapezoid(values, dt):
    return math.fsum((a + b) * dt / 2 for a, b in zip(values[:-1], values[1:], strict=True))


def native_integral(values, dt, substeps):
    from oeal.multiphysics import rk4

    state = np.zeros(1)
    h = dt / substeps
    for a, b in zip(values[:-1], values[1:], strict=True):
        for i in range(substeps):
            state = rk4(lambda t, _x, a=a, b=b: np.array([a + (b - a) * t / dt]), i * h, state, h)
    return float(state[0]), (len(values) - 1) * substeps


def extract_window(im, velocity, channel, panel, a, b, training):
    y0, y1 = (86, 322) if panel == 0 else (332, 567)
    mask = component(im[y0:y1, a - 2 : b + 3])
    ends = []
    for x in (a, b):
        boxes = [column_box(mask, k, a - 2, y0, panel)[0] for k in range(x - 2, x + 3)]
        center = column_box(mask, x, a - 2, y0, panel)[1]
        ends.append(([min(v[0] for v in boxes), max(v[1] for v in boxes)], center))
    delta = [ends[1][0][0] - ends[0][0][1], ends[1][0][1] - ends[0][0][0]]
    center_delta = ends[1][1] - ends[0][1]
    intervals = []
    # Include every discrete endpoint aperture in +/-2 pixels, not a
    # guaranteed continuous source-time error bound.
    for x0 in range(a - 2, a + 3):
        for x1 in range(b - 2, b + 3):
            intervals.append(
                [trapezoid([velocity[x][0][i] for x in range(x0, x1 + 1)], DT) for i in (0, 1)]
            )
    integral_box = [min(v[0] for v in intervals), max(v[1] for v in intervals)]
    values = [velocity[x][1] for x in range(a, b + 1)]
    integral = trapezoid(values, DT)
    coarse, n1 = native_integral(values, DT, 1)
    fine, n2 = native_integral(values, DT, 2)
    return dict(
        channel=channel,
        training=training,
        time_window_s=[(a - 186) * DT, (b - 186) * DT],
        angle_start_box_rad=ends[0][0],
        angle_end_box_rad=ends[1][0],
        angle_delta_box_rad=delta,
        angle_delta_center_rad=center_delta,
        velocity_integral_box_pu_s=integral_box,
        velocity_integral_center_pu_s=integral,
        native_integral_coarse_pu_s=coarse,
        native_integral_fine_pu_s=fine,
        native_steps=[n1, n2],
        native_integral_error_pu_s=[abs(coarse - integral), abs(fine - integral)],
    )


def overlap(a, b):
    return a[0] <= b[1] and b[0] <= a[1]


def product(a, b):
    q = [x * y for x in a for y in b]
    return [min(q), max(q)]


def report(pdf):
    guard(pdf)
    from PIL import Image

    with tempfile.TemporaryDirectory() as td:
        prefix = str(Path(td) / "source")
        subprocess.run(
            ["pdftoppm", "-f", "7", "-l", "7", "-r", "300", "-png", str(pdf), prefix],
            check=True,
            capture_output=True,
        )
        im = np.asarray(Image.open(prefix + "-7.png").convert("L"))[980:2120, 350:1300]
    speed_meas = speed_trace(im, 3)
    speed_est = speed_trace(im, 2)
    train = extract_window(im, speed_meas, "measured", 1, *TRAIN, True)
    d = train["angle_delta_box_rad"]
    v = train["velocity_integral_box_pu_s"]
    if v[0] <= 0 <= v[1]:
        raise ValueError("training denominator sign unresolved")
    ratios = [a / b for a in d for b in v]
    learned = [min(ratios), max(ratios)]
    rows = []
    for channel, panel, vel in (("measured", 1, speed_meas), ("estimated", 0, speed_est)):
        for a, b in HELD:
            row = extract_window(im, vel, channel, panel, a, b, False)
            hypotheses = dict(
                positive_60=[math.tau * 60] * 2,
                negative_60=[-math.tau * 60] * 2,
                positive_120=[math.tau * 120] * 2,
                negative_120=[-math.tau * 120] * 2,
                measured_late_calibration=learned,
            )
            row["predictions"] = {}
            for key, scale in hypotheses.items():
                predicted = product(row["velocity_integral_box_pu_s"], scale)
                row["predictions"][key] = dict(
                    angle_delta_box_rad=predicted,
                    overlaps_source=overlap(predicted, row["angle_delta_box_rad"]),
                )
            rows.append(row)
    return dict(
        source_sha256=PDF_SHA,
        doi="10.1109/28.370269",
        source_flux_percent=33,
        source_torque_percent=10,
        source_position_unit="electrical rad",
        source_velocity_unit="p.u.",
        source_pu_base_rad_s=None,
        source_direction_convention=None,
        source_raw_synchronized_samples=False,
        measured_training=train,
        trained_scale_box_rad_per_pu_s=learned,
        trained_scale_center_rad_per_pu_s=train["angle_delta_center_rad"]
        / train["velocity_integral_center_pu_s"],
        held_rows=rows,
        original_scientific_acceptance=False,
        hardware_acceptance=False,
    )


def publish(pdf, out):
    out = Path(out).absolute()
    if out.resolve() != out or out.exists() or out.is_symlink():
        raise FileExistsError("fresh output required")
    data = json.dumps(report(pdf), sort_keys=True, indent=2, allow_nan=False) + "\n"
    tmp = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w", encoding="utf-8", dir=out.parent, delete=False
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
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--pdf", type=Path, required=True)
    p.add_argument("--output", type=Path, required=True)
    a = p.parse_args()
    publish(a.pdf, a.output)


if __name__ == "__main__":
    main()

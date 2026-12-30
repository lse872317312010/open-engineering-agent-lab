"""Boglietti Fig12 independent palette/conditional conduction-chain audit."""

import argparse
import hashlib
import json
import os
import subprocess
import tempfile
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
PDF_SHA = "6ae2b3747513e57b13c220f65058351ff282827a772127233e70502bdc87e30c"
CORE_SHA = "093bd7a0374a262343661903f5908a4833d64a8906ba0d7c24ae35df684cbcae"
STATIONS = (260, 320, 380, 430, 480, 530, 580, 620)
# PDF p9, 230dpi, crop (950,0)-(1950,1300). Each map has its own
# printed temperature scale, despite matching RGB palette.
PANELS = (
    (
        "left",
        175,
        420,
        296,
        60,
        243,
        870,
        (242, 351, 654, 874),
        (
            442,
            439,
            435,
            431,
            428,
            424,
            420,
            417,
            413,
            409,
            406,
            402,
            398,
            395,
            391,
            387,
            384,
            380,
            376,
            373,
            369,
        ),
    ),
    (
        "right",
        645,
        825,
        736,
        542,
        246,
        870,
        (696, 781, 660, 874),
        (
            422,
            419,
            416,
            412,
            409,
            406,
            403,
            399,
            396,
            393,
            390,
            387,
            383,
            380,
            377,
            374,
            371,
            367,
            364,
            361,
            358,
        ),
    ),
)


def guard(pdf):
    p = Path(pdf)
    if p.resolve() != p.absolute() or not p.is_file() or p.stat().st_size != 1328154:
        raise ValueError("wrong Boglietti PDF")
    if hashlib.sha256(p.read_bytes()).hexdigest() != PDF_SHA:
        raise ValueError("wrong Boglietti PDF")
    core = ROOT / "src/oeal/multiphysics.py"
    if core.resolve() != core or hashlib.sha256(core.read_bytes()).hexdigest() != CORE_SHA:
        raise ValueError("reviewed native core differs")


def classify(rgb, palette):
    d = np.linalg.norm(rgb[..., None, :] - palette, axis=-1)
    return d.argmin(axis=-1), d.min(axis=-1)


def binbox(i, labels):
    return [labels[i + 1], labels[i]]


def source(pdf):
    guard(pdf)
    from PIL import Image

    with tempfile.TemporaryDirectory() as td:
        prefix = str(Path(td) / "source")
        subprocess.run(
            ["pdftoppm", "-f", "9", "-l", "9", "-r", "230", "-png", str(pdf), prefix],
            check=True,
            capture_output=True,
        )
        im = np.asarray(
            Image.open(prefix + "-09.png").convert("RGB").crop((950, 0, 1950, 1300)), dtype=float
        )
    output = []
    for name, x0, x1, cx, bx, top, bot, wind, labels in PANELS:
        palette = []
        for i in range(20):
            y = round(top + (bot - top) * (i + 0.5) / 20)
            palette.append(np.median(im[y - 2 : y + 3, bx - 2 : bx + 3], axis=(0, 1)))
        palette = np.array(palette)
        if min(np.linalg.norm(palette[i] - palette[i + 1]) for i in range(19)) < 25:
            raise ValueError("source palette bins not separable")
        xw0, xw1, yw0, yw1 = wind
        lab, dist = classify(im[yw0:yw1, xw0:xw1], palette)
        valid_count = int(np.count_nonzero(dist <= 35))
        red_count = int(np.count_nonzero((lab == 0) & (dist <= 35)))
        if red_count < 30:
            raise ValueError("source hottest displayed color bin absent")
        widths = []
        for y in range(STATIONS[0], STATIONS[-1] + 1):
            p = im[y, x0:x1]
            xs = np.flatnonzero(p.max(axis=1) - p.min(axis=1) > 80)
            if len(xs) < 100 or max(xs) - min(xs) + 1 != len(xs):
                raise ValueError("source solid width not continuous")
            widths.append(int(len(xs)))
        stations = []
        for y in STATIONS:
            lab, dist = classify(im[y - 2 : y + 3, cx - 2 : cx + 3], palette)
            if np.max(dist) > 35:
                raise ValueError("source centerline color ambiguous")
            indices = set(int(i) for i in lab.ravel())
            stations.append(
                dict(
                    y_pixel=y,
                    source_temperature_K=[
                        min(labels[i + 1] for i in indices),
                        max(labels[i] for i in indices),
                    ],
                    width_px=widths[y - STATIONS[0]],
                )
            )
        output.append(
            dict(
                design=name,
                source_colorbar_labels_K=list(labels),
                hottest_visible_color_bin_K=binbox(0, labels),
                hottest_palette_pixel_count=red_count,
                valid_palette_pixels=valid_count,
                stations=stations,
                widths=widths,
            )
        )
    return output


def cumulative(widths):
    inv = 1 / np.array(widths, dtype=float)
    return np.r_[0.0, np.cumsum((inv[1:] + inv[:-1]) / 2)]


def native_chain(resistances, ends, dt, duration=12.0):
    from oeal.multiphysics import rk4

    r = np.array(resistances, dtype=float)
    # Relative resistance sum 1, arbitrary capacities 1 and normalized
    # time. Endpoints are held local color-box midpoint temperatures.
    state = np.full(len(r) - 1, ends[0], dtype=float)

    def rhs(_t, x):
        full = np.r_[ends[0], x, ends[1]]
        flux = np.diff(full) / r
        return np.diff(flux)

    n = round(duration / dt)
    for k in range(n):
        state = rk4(rhs, k * dt, state, dt)
    return state, n, float(np.max(abs(rhs(duration, state))))


def overlap(a, b):
    return a[0] <= b[1] and b[0] <= a[1]


def difference(a, b):
    return [a[0] - b[1], a[1] - b[0]]


def envelope(a, b, f):
    z = [x + (y - x) * q for x in a for y in b for q in f]
    return [min(z), max(z)]


def design_report(item):
    widths = np.array(item.pop("widths"), dtype=float)
    base = cumulative(widths)
    low_r = cumulative(widths + 2)
    high_r = cumulative(widths - 2)
    indices = np.array(STATIONS) - STATIONS[0]
    f = base[indices] / base[-1]
    r = np.diff(f)
    stations = item["stations"]
    t0, t1 = stations[0]["source_temperature_K"], stations[-1]["source_temperature_K"]
    ends = [sum(t0) / 2, sum(t1) / 2]
    independent = ends[0] + (ends[1] - ends[0]) * f[1:-1]
    coarse, n1, e1 = native_chain(r, ends, 0.01)
    fine, n2, e2 = native_chain(r, ends, 0.005)
    for j, idx in enumerate(indices[1:-1], 1):
        a = low_r[idx]
        b = high_r[-1] - high_r[idx]
        flo = a / (a + b)
        a = high_r[idx]
        b = low_r[-1] - low_r[idx]
        fhi = a / (a + b)
        pred = envelope(t0, t1, [flo, fhi])
        uniform = idx / indices[-1]
        uni = envelope(t0, t1, [uniform, uniform])
        row = stations[j]
        source_box = row["source_temperature_K"]
        row.update(
            role="held_interior",
            shape_fraction=float(f[j]),
            shape_fraction_box=[float(flo), float(fhi)],
            native_midpoint_K=float(fine[j - 1]),
            analytic_midpoint_K=float(independent[j - 1]),
            predicted_shape_box_K=[float(x) for x in pred],
            shape_box_overlap=bool(overlap(pred, source_box)),
            shape_midpoint_inside=bool(source_box[0] <= fine[j - 1] <= source_box[1]),
            uniform_box_K=[float(x) for x in uni],
            uniform_box_overlap=bool(overlap(uni, source_box)),
            uniform_midpoint_K=ends[0] + (ends[1] - ends[0]) * uniform,
        )
    stations[0]["role"] = stations[-1]["role"] = "endpoint_calibration"
    item["relative_resistances"] = [float(x) for x in r]
    item["native_relaxation"] = dict(
        coarse_steps=n1,
        fine_steps=n2,
        coarse_normalized_residual_K=e1,
        fine_normalized_residual_K=e2,
        coarse_independent_max_error_K=float(np.max(abs(coarse - independent))),
        fine_independent_max_error_K=float(np.max(abs(fine - independent))),
    )
    item["hotspot_minus_local_top_K"] = difference(item["hottest_visible_color_bin_K"], t0)
    return item


def report(pdf):
    left, right = [design_report(a) for a in source(pdf)]
    delta = difference(left["hottest_visible_color_bin_K"], right["hottest_visible_color_bin_K"])
    local_delta = difference(left["hotspot_minus_local_top_K"], right["hotspot_minus_local_top_K"])
    left_rise, right_rise = left["hotspot_minus_local_top_K"], right["hotspot_minus_local_top_K"]
    # Only a conditional temperature-rise/power proxy ratio; local top
    # is NOT coolant and actual copper volume/loss unknown.
    powers = []
    for pr in (0.7, 1.0, 1.3):
        powers.append(
            dict(
                assumed_right_left_total_power_ratio=pr,
                conditional_local_rise_per_power_ratio=[
                    right_rise[0] / left_rise[1] / pr,
                    right_rise[1] / left_rise[0] / pr,
                ],
            )
        )
    return dict(
        doi="10.1109/TIE.2008.2011622",
        source_sha256=PDF_SHA,
        source_fig12_prediction_not_measurement=True,
        source_equal_current_density=True,
        source_total_copper_loss_W=None,
        source_k_W_mK=None,
        source_depth_m=None,
        source_boundary_conditions=None,
        designs=[left, right],
        source_left_minus_right_hottest_visible_K=delta,
        source_left_minus_right_local_rise_K=local_delta,
        equal_palette_color_wrong_assumed_temperature_difference_K=0,
        conditional_rise_per_power_sensitivity=powers,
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

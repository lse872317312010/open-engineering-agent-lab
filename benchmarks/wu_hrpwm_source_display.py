"""Wu high-resolution PWM original display audit; no raw waveform reconstruction."""

import argparse
import hashlib
import json
import math
from pathlib import Path

import numpy as np

from benchmarks.frontier_wu_hrpwm import verify_pdf
from benchmarks.zhu_deadbeat_prediction import output_paths, publish
from oeal.paper_source import ingest_source

DOI = "10.3390/act14040181"
PDF = "2a108c4321aa77e714f72f4e13734e228bd5fb84e4e0d86f09d27fb4151fa3c6"
PPM = {
    11: "64b34aeaa7cc9a09c24e99f7ee5a7ff4664e2ab3d52d7968e4e67d9b8c26a0da",
    14: "721c15a807e48e328667ae59380292ddc6bed6a6b300f63530da87bc4da9dae0",
}
HEADER = b"P6\n1489 2105\n255\n"
SIZE = 37468741


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def source(pdf):
    verify_pdf(pdf)
    try:
        ingest_source(pdf, citation=DOI)
    except ValueError as e:
        if "size" not in str(e) and "large" not in str(e):
            raise
        return dict(status="rejected", reason=str(e), pdf_bytes=SIZE)
    raise ValueError("expected strict source-size refusal")


def pixels(root, n):
    p = root / f"raw-{n}.ppm"
    if p.is_symlink() or not p.is_file() or p.stat().st_size != len(HEADER) + 1489 * 2105 * 3:
        raise ValueError("source raster identity mismatch")
    a = p.read_bytes()
    if sha(a) != PPM[n] or not a.startswith(HEADER):
        raise ValueError("source raster identity mismatch")
    return np.frombuffer(a[len(HEADER) :], dtype=np.uint8).reshape(2105, 1489, 3).astype(int)


def bands(mask, box):
    y0, y1, x0, x1 = box
    cols = np.where(mask[y0:y1, x0:x1].sum(0) > 1)[0] + x0
    groups = [x for x in np.split(cols, np.where(np.diff(cols) > 2)[0] + 1) if len(x) > 1]
    if len(groups) != 16:
        raise ValueError("source 16 edge bands unresolved")
    return np.array([np.mean(x) for x in groups])


def figure11(im, guard):
    if guard not in (3, 6):
        raise ValueError("reviewed pixel guard must be 3 or 6")
    r, g, b = (im[:, :, i] for i in range(3))
    mask = (
        (np.maximum.reduce([r, g, b]) - np.minimum.reduce([r, g, b]) > 22)
        & (np.maximum.reduce([r, g, b]) < 235)
        & (b < 220)
    )
    pos = bands(mask, (710, 721, 650, 1250))
    neg = bands(mask, (899, 909, 465, 1067))
    # Zoom grids x429..1365 = ten 2ns divisions per source Z1/Z3 readout.
    ns_px = 20 / 936
    # 3/6px uncertainty on each grid endpoint and each edge-band center.
    scale_lo, scale_hi = 20 / (936 + 2 * guard), 20 / (936 - 2 * guard)
    rows = []
    for name, x in (("positive_rise", pos), ("negative_fall", neg)):
        gaps = np.diff(x)
        mean = (x[-1] - x[0]) / 15
        rows.append(
            dict(
                edge=name,
                visible_edges=len(x),
                consecutive_gaps=len(gaps),
                mean_spacing_ps=1000 * mean * ns_px,
                mean_spacing_interval_ps=[
                    1000 * (mean - 2 * guard / 15) * scale_lo,
                    1000 * (mean + 2 * guard / 15) * scale_hi,
                ],
                adjacent_min_ps=1000 * float(min(gaps)) * ns_px,
                adjacent_max_ps=1000 * float(max(gaps)) * ns_px,
                all_adjacent_intervals_include_800=all(
                    (gap - 2 * guard) * scale_lo <= 0.8 <= (gap + 2 * guard) * scale_hi
                    for gap in gaps
                ),
            )
        )
    # Scope cursors are blue vertical lines, independent from 50% edge bands.
    blue = (b - r > 50) & (b - g > 35) & (b > 110)
    cursor = []
    for x0, x1 in ((480, 499), (668, 685)):
        count = blue[639:1005, x0:x1].sum(axis=0)
        cursor.append(x0 + int(np.argmax(count)))
    dx = cursor[1] - cursor[0]
    midpoint = pos[0] - neg[0]
    return dict(
        guard_px=guard,
        rows=rows,
        grid_ps_per_px=1000 * ns_px,
        single_pixel_guard_ps=1000 * guard * ns_px,
        source_jitter_rms_ps=31.7,
        jitter_independently_resolved=31.7 >= 1000 * guard * ns_px,
        scope_cursor_deadtime_ns=dx * ns_px,
        scope_cursor_deadtime_interval_ns=[
            (dx - 2 * guard) * scale_lo,
            (dx + 2 * guard) * scale_hi,
        ],
        first_edge_band_midpoint_gap_ns=float(midpoint * ns_px),
        midpoint_gap_interval_ns=[
            float((midpoint - 2 * guard) * scale_lo),
            float((midpoint + 2 * guard) * scale_hi),
        ],
        source_deadtime_ns=4.0,
        source_resolution_ps=800.0,
        scope_frequency_khz=78.12451,
        period_from_frequency_us=1000 / 78.12451,
        period_from_counts_us=16000 * 800 / 1e6,
        printed_period_us=1.28,
    )


def points(mask, box, axes, window):
    x0, x1, y0, y1 = box
    base_x, base_t, time_px, top_y, top_i, amp_px = axes
    rows = []
    for x in range(x0, x1):
        ys = np.where(mask[y0:y1, x])[0] + y0
        t = base_t + (x - base_x) * time_px
        if len(ys) and window[0] <= t <= window[1]:
            rows.append([t, top_i + (top_y - max(ys)) * amp_px, top_i + (top_y - min(ys)) * amp_px])
    if len(rows) < 100:
        raise ValueError("source current stroke unresolved")
    return np.array(rows)


def design(t):
    return np.column_stack((np.ones(len(t)), np.sin(10 * np.pi * t), np.cos(10 * np.pi * t)))


def summarize(p, fit, amp_px, time_px, guard):
    a = design(p[:, 0])
    residual = p[:, 1:] - a @ fit[:, None]
    span = float(residual[:, 1].max() - residual[:, 0].min())
    # Fixed fitted display trend only. Not a raw measurement uncertainty
    # or refit confidence bound; combined guard includes local slope/time.
    amp = float(np.linalg.norm(fit[1:]))
    ypad = 2 * guard * amp_px
    combined = ypad + 2 * guard * time_px * 10 * math.pi * amp
    return dict(
        visible_columns=len(p),
        detrended_span_ma=span,
        vertical_only_interval_ma=[max(0.0, span - ypad), span + ypad],
        fixed_fit_time_and_vertical_interval_ma=[max(0.0, span - combined), span + combined],
    )


def figure15(im, guard):
    if guard not in (3, 6):
        raise ValueError("reviewed pixel guard must be 3 or 6")
    r, g, b = (im[:, :, i] for i in range(3))
    mask = (b - r > 50) & (b - g > 50) & (b > 100) & (r < 140) & (g < 160)
    # Source axes Fig15a x143..621: 0..0.4s, y984..1313: 50..10mA.
    axes = (143, 0.0, 0.4 / 478, 984, 50.0, 40 / 329)
    # Zoom Fig15b x906..1382: .19.. .21s, y987..1313: 33..25mA.
    zoom_axes = (906, 0.19, 0.02 / 476, 987, 33.0, 8 / 326)
    rows = []
    windows = ((0.003, 0.197), (0.203, 0.397))
    zoom_windows = ((0.1902, 0.1995), (0.2005, 0.2098))
    for name, window, zoom_window, reported in zip(
        ("CA-PWM", "CA-HRPWM"), windows, zoom_windows, (4.0, 2.0), strict=True
    ):
        p = points(mask, (145, 621, 985, 1313), axes, window)
        a = design(p[:, 0])
        fit = np.linalg.solve(a.T @ a, a.T @ np.mean(p[:, 1:], axis=1))
        q = points(mask, (908, 1381, 990, 1313), zoom_axes, zoom_window)
        rows.append(
            dict(
                mode=name,
                source_reported_max_ripple_ma=reported,
                fitted_display_offset_ma=float(fit[0]),
                fitted_display_amplitude_ma=float(np.linalg.norm(fit[1:])),
                fitted_display_phase_deg=float(np.degrees(np.arctan2(fit[2], fit[1]))),
                main=summarize(p, fit, axes[-1], axes[2], guard),
                zoom=summarize(q, fit, zoom_axes[-1], zoom_axes[2], guard),
            )
        )
    old, new = [x["main"]["detrended_span_ma"] for x in rows]
    return dict(
        guard_px=guard,
        rows=rows,
        display_main_reduction_percent=100 * (old - new) / old,
        trend="Separate least-squares 5Hz offset/sine/cosine fits to visible main stroke centers; "
        "same fit evaluated in zoom. Not original command trace, current samples or ripple metric.",
        source_sine_hz=5,
        source_sine_amplitude_ma=10,
        source_sine_offset_ma=30,
        source_hrpwm_enable_s=0.2,
        source_host_observation_hz=40000,
        source_pwm_hz=78125,
    )


def run(pdf, pages):
    intake = source(pdf)
    f11 = pixels(pages, 11)
    f15 = pixels(pages, 14)
    return dict(
        doi=DOI,
        pdf_sha256=PDF,
        pdf_size=SIZE,
        ppm_sha256={str(k): v for k, v in PPM.items()},
        intake=intake,
        scientific_acceptance=False,
        scope=(
            "Independent display aperture only; no raw current, oscilloscope samples "
            "or original experimental reproduction."
        ),
        figure11=[figure11(f11, g) for g in (3, 6)],
        figure15=[figure15(f15, g) for g in (3, 6)],
    )


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--pdf", type=Path, required=True)
    p.add_argument("--pages", type=Path, required=True)
    p.add_argument("--output", type=Path, required=True)
    a = p.parse_args()
    output_paths(a.output)
    result = run(a.pdf, a.pages)
    raw = (
        json.dumps(result, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n"
    ).encode()
    receipt = dict(
        doi=DOI,
        pdf_sha256=PDF,
        entry_sha256=sha(Path(__file__).read_bytes()),
        result_sha256=sha(raw),
    )
    publish(
        a.output, raw, (json.dumps(receipt, sort_keys=True, separators=(",", ":")) + "\n").encode()
    )


if __name__ == "__main__":
    main()

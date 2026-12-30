"""Zhao exact source Fig13/16 display bounds, not author raw data or a new solver."""

import argparse
import hashlib
import json
import subprocess
from pathlib import Path

import numpy as np

from benchmarks.zhu_deadbeat_prediction import output_paths, publish
from oeal.paper_source import ingest_source

DOI = "10.3390/machines14091041"
PDF = "301f31233fedf25d7ed3705592d6044b53fecebdb5df29325d1ccdf3f2d69e67"
SIZE = 9194166
PPM = {
    20: "fd345e13e43063ef813080359bc9cc4773b8ea5f3966dc786a8786fedc22962c",
    22: "342db39801ca1e1a276a5f3f1fc7455fea00e7b9fb5f59332679e4ea95ddc1c5",
}
RAW = "0f257209c32e0c11aba7d5107df2062c1c4a2f1620b7b42b4d98f2025f9e04d1"
GLYPHS = [
    [3, 1545, 1],
    [4, 651, 1],
    [4, 1466, 1],
    [4, 1501, 1],
    [5, 323, 18],
    [5, 340, 19],
    [6, 505, 18],
    [6, 515, 19],
    [7, 2201, 16],
    [7, 2203, 17],
    [7, 2205, 1],
    [9, 177, 1],
    [10, 109, 8],
    [10, 1962, 16],
    [10, 1964, 17],
    [11, 857, 18],
    [11, 876, 19],
    [16, 201, 2],
    [16, 203, 1],
    [16, 205, 3],
]
HEADER = b"P6\n1489 2105\n255\n"


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def pin(path, digest, size):
    if path.is_symlink() or not path.is_file() or path.stat().st_size != size:
        raise ValueError("source identity mismatch")
    raw = path.read_bytes()
    if sha(raw) != digest:
        raise ValueError("source identity mismatch")
    return raw


def source_intake(pdf):
    raw = pin(pdf, PDF, SIZE)
    try:
        ingest_source(pdf, citation=DOI)
    except ValueError as e:
        if str(e) != "empty or invalid page text; no OCR or guess fallback":
            raise
        b = subprocess.run(
            ["pdftotext", "-enc", "UTF-8", "-", "-"], input=raw, capture_output=True, check=True
        ).stdout
        glyphs = [
            [i, j, ord(c)]
            for i, p in enumerate(b.decode().split("\f"), 1)
            for j, c in enumerate(p)
            if ord(c) < 32 and c not in "\r\n\t"
        ]
        if sha(b) != RAW or len(b) != 64501 or glyphs != GLYPHS:
            raise ValueError("strict extraction evidence mismatch") from e
        return dict(
            status="rejected",
            reason=str(e),
            raw_sha256=RAW,
            raw_bytes=len(b),
            control_glyphs=glyphs,
        )
    raise ValueError("expected strict extraction refusal")


def pixels(root, n):
    a = pin(root / f"raw-{n}.ppm", PPM[n], len(HEADER) + 1489 * 2105 * 3)
    if not a.startswith(HEADER):
        raise ValueError("raster geometry mismatch")
    return np.frombuffer(a[len(HEADER) :], dtype=np.uint8).reshape(2105, 1489, 3).astype(int)


def centers(mask, x0, x1, y0, y1):
    points = []
    for x in range(x0, x1):
        top = y1(x) if callable(y1) else y1
        ys = np.where(mask[y0:top, x])[0] + y0
        if len(ys):
            points.append((x, float(np.median(ys))))
    if not points:
        raise ValueError("source display not resolved")
    return points


def figure13(im, guard=3):
    if guard not in (3, 6):
        raise ValueError("reviewed pixel guard must be 3 or 6")
    r, g, b = (im[:, :, n] for n in range(3))
    colors = {
        "B": (b - r > 35) & (b - g > 12) & (b > 90) & (r < 120),
        "RTLS": (g - r > 25) & (g - b > 20) & (r < 150),
        "E": (r - g > 50) & (r - b > 30) & (g < 130),
    }
    # Axis 0–1 second x617–894; 940–1010rpm y1113–782.
    x0, pxs = 617, 277
    y940, pxrpm = 1113, 331 / 70
    y980 = y940 - 40 * pxrpm
    reported = [
        (55.04, 1.43, 1.364, 0.079),
        (47.51, 1.24, 0.867, 0.050),
        (42.30, 1.10, 0.827, 0.048),
    ]
    out = []
    for (name, mask), (drop, drop_sd, rec, rec_sd) in zip(colors.items(), reported, strict=True):
        # Avoid the colored legend. Restrict to 0–1.62s, where all crossing
        # extrema are visible. No interpolation across dashed path gaps.
        pts = centers(mask, 617, 1065, 783, lambda x: 1055 if x >= 990 else 1109)
        peak = max(pts, key=lambda p: p[1])
        lower = [(x, y) for x, y in pts if y > y980 + guard]
        if not lower:
            raise ValueError("no definitely below-threshold source point")
        last = lower[-1]
        upper = [(x, y) for x, y in pts if x > last[0] and y < y980 - guard]
        if not upper:
            raise ValueError("no definitely above-threshold source point")
        first = upper[0]
        # This is a visible crossing interval, not a 50ms continuous recovery
        # measurement. Axis/timing uncertainty is expanded by guard pixels.
        interval = [(last[0] - x0 - guard) / pxs, (first[0] - x0 + guard) / pxs]
        min_rpm = 940 + (y940 - peak[1]) / pxrpm
        out.append(
            dict(
                scheme=name,
                visible_min_rpm=min_rpm,
                visible_drop_rpm=1000 - min_rpm,
                visible_drop_interval_rpm=[
                    1000 - min_rpm - guard / pxrpm,
                    1000 - min_rpm + guard / pxrpm,
                ],
                summary_drop_mean_rpm=drop,
                summary_drop_sd_rpm=drop_sd,
                visible_reentry_interval_s=interval,
                summary_recovery_mean_s=rec,
                summary_recovery_sd_s=rec_sd,
                summary_mean_outside_display=not interval[0] <= rec <= interval[1],
                after_visible_crossing_points=sum(x >= first[0] for x, _ in pts),
                visible_after_crossing_below_with_guard=sum(
                    x >= first[0] and y > y980 + guard for x, y in pts
                ),
                last_certain_below_px=list(last),
                first_certain_above_px=list(first),
            )
        )
    return out


def figure16(im, guard=3):
    if guard not in (3, 6):
        raise ValueError("reviewed pixel guard must be 3 or 6")
    r, g, b = (im[:, :, n] for n in range(3))
    blue = (b - r > 35) & (b - g > 15) & (r < 150)
    green = (g - r > 35) & (g - b > 20) & (r < 120)
    violet = (b - g > 30) & (r - g > 15) & (b > 90) & (r < 180)
    # Fig16 local window label .84–1.12s, x1046–1237.
    scale = 0.28 / 191

    def time(x):
        return 0.84 + (x - 1046) * scale

    en = centers(green, 1047, 1237, 650, 763)
    low = [x for x, y in en if y > 700]
    if not low:
        raise ValueError("HOLD state display unresolved")
    q = centers(blue, 1047, 1160, 477, 634)
    cross = [(x, y) for x, y in q if 551 <= y <= 565]
    if not cross:
        raise ValueError("current zero-crossing display unresolved")
    v = centers(violet, 1102, 1209, 858, 884)
    # Voltage axis .613 V at y921 and .615 V at y846.
    pxv = 75 / 0.002
    lo, hi = min(y for _, y in v), max(y for _, y in v)
    nominal = 0.613 + (921 - float(np.median([y for _, y in v]))) / pxv
    return dict(
        guard_px=guard,
        hold_start_interval_s=[time(min(low) - guard), time(min(low) + guard)],
        hold_end_interval_s=[time(max(low) - guard), time(max(low) + guard)],
        duration_interval_s=[
            (max(low) - min(low) - 2 * guard) * scale,
            (max(low) - min(low) + 2 * guard) * scale,
        ],
        measured_current_zero_interval_s=[time(cross[0][0] - guard), time(cross[-1][0] + guard)],
        visible_hold_voltage_center_v=nominal,
        visible_hold_centerline_span_v=(hi - lo) / pxv,
        pixel_guard_v=guard / pxv,
        source_display_delta_v=4e-5,
        delta_independently_resolved=4e-5 >= guard / pxv,
        source_hold_start_s=0.920,
        source_hold_end_s=1.080,
        source_current_zero_s=0.934,
        source_hold_min_updates=16,
        source_slow_hz=100,
        source_voltage_hold_v=0.6143,
        release_current_a=0.30,
        release_required_updates=2,
        nominal_source_hold_s=16 / 100,
        raw_health_sequence_available=False,
        exact_equation30_hold_stored_register_changes_v=0.0,
    )


def run(pdf, pages):
    intake = source_intake(pdf)
    fig13 = pixels(pages, 20)
    fig16 = pixels(pages, 22)
    return dict(
        doi=DOI,
        pdf_sha256=PDF,
        pdf_size=SIZE,
        ppm_sha256={str(k): v for k, v in PPM.items()},
        intake=intake,
        scientific_acceptance=False,
        scope=(
            "Source display bounds only; no original raw traces, no independent hardware "
            "or author ASMO/PLL reproduction."
        ),
        source=dict(
            load_step_nm=0.5,
            mechanical_rpm=1000,
            speed_visualization_window_ms=45,
            error_visualization_window_ms=30,
            recovery_band_percent=2,
            recovery_required_ms=50,
            n=3,
            phase_current_thd_percent=[5.94, 4.26, 3.14],
            source_compensates_observer_voltage=True,
            source_hold_display_quantization_explicit=True,
            table2_sample_hz=10000,
            table2_pwm_hz=10000,
        ),
        figure13=[dict(guard_px=g, rows=figure13(fig13, g)) for g in (3, 6)],
        figure16=[figure16(fig16, g) for g in (3, 6)],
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

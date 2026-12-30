"""Wensing source Fig13–15 force-tracking visible vector path diagnostic."""

import argparse
import hashlib
import json
import math
from pathlib import Path

import numpy as np

from oeal.multiphysics import rk4

SHA = "839c9d00d293c638494e612e9e4e88d4c704a636a171a0804f59be575ebdf3f4"
# x0/x100, y0/y-positive tick, increment, gray, blue, red, Table II percentage
PANELS = (
    (0.579, "fx", (4, 5, 19, 20, 50), range(21, 25), range(25, 26), range(26, 27), 24.35),
    (0.579, "fz", (29, 30, 41, 42, 100), range(47, 51), range(51, 54), range(54, 77), 18.20),
    (0.410, "fx", (86, 87, 97, 98, 50), range(99, 103), range(103, 104), range(104, 105), 27.54),
    (
        0.410,
        "fz",
        (107, 108, 115, 116, 100),
        range(121, 125),
        range(125, 127),
        range(127, 157),
        14.19,
    ),
    (
        0.298,
        "fx",
        (167, 168, 178, 179, 50),
        range(180, 184),
        range(184, 185),
        range(185, 186),
        33.52,
    ),
    (
        0.298,
        "fz",
        (188, 189, 196, 197, 100),
        range(202, 206),
        range(206, 209),
        range(209, 239),
        22.91,
    ),
)


def extract_segments(drawings, indices, color, x0, scale, y0, gain):
    out = []
    for i in indices:
        d = drawings[i]
        c = d["color"]
        if c is None or max(abs(a - b) for a, b in zip(c, color, strict=True)) > 0.01:
            raise ValueError("source trace color association differs")
        for item in d["items"]:
            if item[0] != "l":
                raise ValueError("unexpected source vector trace primitive")
            a, b = item[1:3]
            x1, x2 = (a.x - x0) * scale, (b.x - x0) * scale
            if x2 < x1 - 1e-8:
                raise ValueError("source path is not chronological")
            if x2 > x1 + 1e-10:
                out.append((x1, x2, (y0 - a.y) * gain, (y0 - b.y) * gain))
    out.sort()
    if any(b[0] < a[1] - 1e-6 for a, b in zip(out[:-1], out[1:], strict=True)):
        raise ValueError("source visible path segments overlap")
    return out


def interpolate(s, x):
    return s[2] + (s[3] - s[2]) * (x - s[0]) / (s[1] - s[0])


def common_segments(a, b, start, end):
    i = j = 0
    out = []
    while i < len(a) and j < len(b):
        aa, bb = a[i], b[j]
        left = max(start, aa[0], bb[0])
        right = min(end, aa[1], bb[1])
        if right > left + 1e-10:
            out.append(
                (
                    left,
                    right,
                    interpolate(aa, left),
                    interpolate(aa, right),
                    interpolate(bb, left),
                    interpolate(bb, right),
                )
            )
        if aa[1] < bb[1]:
            i += 1
        else:
            j += 1
    return out


def abs_area(a, b, h):
    if a * b >= 0:
        return h * (abs(a) + abs(b)) / 2
    return h * (a * a + b * b) / (2 * (abs(a) + abs(b)))


def integrals(segments):
    from scipy.integrate import quad

    sums = np.zeros(7)
    check = 0.0
    native_steps = 0
    native_max = np.zeros(2)
    for left, right, p0, p1, m0, m1 in segments:
        h = right - left
        e0, e1 = p0 - m0, p1 - m1
        absolute = abs_area(e0, e1, h)
        sq = h * (e0 * e0 + e0 * e1 + e1 * e1) / 3
        ref = (
            h
            * quad(
                lambda u, p0=p0, p1=p1, m0=m0, m1=m1: abs(
                    (1 - u) * p0 + u * p1 - (1 - u) * m0 - u * m1
                ),
                0,
                1,
                points=[-e0 / (e1 - e0)] if e0 * e1 < 0 else None,
                epsabs=1e-9,
            )[0]
        )
        check = max(check, abs(absolute - ref))

        # Native integration of linearly evolving displayed error, splitting its cusp.
        # This is a display-derived error accumulator, not a robot dynamics solver.
        def rhs(u, _, e0=e0, e1=e1, h=h):
            v = e0 + (e1 - e0) * u
            return h * np.array([abs(v), v * v])

        cuts = [0.0, -e0 / (e1 - e0), 1.0] if e0 * e1 < 0 else [0.0, 1.0]
        acc = np.zeros(2)
        for lower, upper in zip(cuts[:-1], cuts[1:], strict=True):
            acc = rk4(rhs, lower, acc, upper - lower)
            native_steps += 1
        native_max = np.maximum(native_max, abs(acc - np.array([absolute, sq])))
        sums += np.array(
            [
                h,
                absolute,
                sq,
                abs_area(p0, p1, h),
                abs_area(m0, m1, h),
                h * (p0 * p0 + p0 * p1 + p1 * p1) / 3,
                h * (m0 * m0 + m0 * m1 + m1 * m1) / 3,
            ]
        )
    return sums, check, native_max, native_steps


def metrics(s):
    return dict(
        common_ms=float(s[0]),
        MAE_N=float(s[1] / s[0]),
        RMSE_N=float(math.sqrt(s[2] / s[0])),
        abs_error_over_abs_proprioceptive_percent=float(100 * s[1] / s[3]),
        abs_error_over_abs_measured_percent=float(100 * s[1] / s[4]),
        rms_over_rms_proprioceptive_percent=float(100 * math.sqrt(s[2] / s[5])),
        rms_over_rms_measured_percent=float(100 * math.sqrt(s[2] / s[6])),
    )


def analyze(d, spec):
    duty, axis, tick, gray, blue, red, reported = spec
    x0 = d[tick[0]]["rect"].x0
    x100 = d[tick[1]]["rect"].x0
    y0 = d[tick[2]]["rect"].y0
    ypos = d[tick[3]]["rect"].y0
    scale = 100 / (x100 - x0)
    gain = tick[4] / (y0 - ypos)
    for i in gray:
        if d[i]["fill"] is None or not 0.9 < d[i]["fill"][0] < 0.95:
            raise ValueError("source gray window association differs")
    windows = []
    for i in (gray.start, gray.start + 2):
        start = min(d[i]["rect"].x0, d[i + 1]["rect"].x0)
        end = max(d[i]["rect"].x1, d[i + 1]["rect"].x1)
        windows.append(((start - x0) * scale, (end - x0) * scale))
    a = extract_segments(d, blue, (0, 0.443, 0.737), x0, scale, y0, gain)
    b = extract_segments(d, red, (1, 0, 0), x0, scale, y0, gain)
    totals = np.zeros(7)
    hops = []
    checks = []
    count = 0
    native_checks = []
    native_count = 0
    for start, end in windows:
        seg = common_segments(a, b, start, end)
        s, err, native_error, n_native = integrals(seg)
        native_checks.append(native_error)
        native_count += n_native
        totals += s
        hops.append(
            dict(window_ms=[start, end], visible_coverage=float(s[0] / (end - start)), **metrics(s))
        )
        count += len(seg)
        checks.append(err)
    pooled = metrics(totals)
    equal = {k: float(np.mean([h[k] for h in hops])) for k in pooled if k.endswith("_percent")}
    return dict(
        duty_ratio=duty,
        axis=axis,
        source_table_percent=reported,
        hops=hops,
        pooled=pooled,
        equal_hop_percent=equal,
        common_piecewise_segments=count,
        independent_abs_integral_error_N_ms=max(checks),
        source_visible_line_segments=[len(a), len(b)],
        native_display_integrator_steps=native_count,
        native_display_integral_max_error_N_ms=float(max(v[0] for v in native_checks)),
        native_display_squared_integral_max_error_N2_ms=float(max(v[1] for v in native_checks)),
    )


def run(pdf):
    pdf = Path(pdf)
    if hashlib.sha256(pdf.read_bytes()).hexdigest() != SHA:
        raise ValueError("wrong source")
    import fitz

    with fitz.open(pdf) as doc:
        d = doc[10].get_drawings()
    if len(d) != 248:
        raise ValueError("source vector topology differs")
    rows = [analyze(d, spec) for spec in PANELS]
    comparisons = {}
    for aggregation in ("pooled", "equal_hop_percent"):
        for metric in rows[0]["equal_hop_percent"]:
            diff = [abs(a[aggregation][metric] - a["source_table_percent"]) for a in rows]
            comparisons[f"{aggregation}:{metric}"] = dict(
                max_abs_percentage_point=max(diff),
                count_within_half_percentage_point=sum(float(v) <= 0.5 for v in diff),
            )
    return dict(
        metric_comparisons=comparisons,
        source_sha256=SHA,
        doi="10.1109/TRO.2016.2640183",
        source="Fig13-15 Table II original author proof page11 visible vector graphics",
        rows=rows,
        original_scientific_acceptance=False,
        hardware_acceptance=False,
    )


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--source-pdf", required=True)
    p.add_argument("--out", required=True)
    a = p.parse_args()
    Path(a.out).write_text(
        json.dumps(run(a.source_pdf), indent=2, sort_keys=True, allow_nan=False) + "\n"
    )


if __name__ == "__main__":
    main()

"""Gao Fig3(a) source vector marker interval, same-data compiled Eq9 witness."""

from __future__ import annotations

import hashlib
import itertools
import json
import math
import sys
from decimal import Decimal, localcontext
from pathlib import Path

from benchmarks import classic_gao_metrics as prior
from benchmarks.classic_paper_components import gao_features, load

ROOT = Path(__file__).resolve().parents[1]
NOTE = "benchmarks/classic_gao_fig3a_temperature.md"
NOTE_SHA = "322315c951ccf05f3688cf69d1f9b1e2b70d11ec3300a89b51c92e066d268ef3"
TEMPERATURES = (15, 20, 25, 30, 35, 40)
COLORS = (
    (0.0, 0.0, 0.0),
    (0.0, 1.0, 1.0),
    (1.0, 0.5019999742507935, 0.0),
    (0.0, 0.0, 1.0),
    (1.0, 0.0, 1.0),
    (1.0, 0.0, 0.0),
)
PINS = prior.PINS | {
    "benchmarks/classic_gao_metrics.py": (
        "1e68c6cf7f5b32a69b336a36545b816dab728a3541dbbbdca0ed0eb170abf424"
    )
}
AXIS_PAD = 0.2


def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def axis_map(v, a, b, values):
    return values[0] + (v - a) * (values[1] - values[0]) / (b - a)


def axis_box(v0, v1, a, b, values):
    vals = [
        axis_map(v, a + d0, b + d1, values)
        for v, d0, d1 in itertools.product((v0, v1), (-AXIS_PAD, AXIS_PAD), (-AXIS_PAD, AXIS_PAD))
    ]
    return min(vals), max(vals)


def direct(v, t):
    """Independent Decimal evaluation of source Eq9; v is actual deg/s, T Celsius."""
    with localcontext() as ctx:
        ctx.prec = 40
        d = Decimal
        w, T = d(str(abs(v))), d(str(t))
        f = d("58.47") + (d("322.6") - d("1.374") * T) * (
            1 - (-w / (d("12.32") + d("3.125") * T)).exp()
        )
        return math.copysign(float(f), v) if v else 0.0


def eq8(v):
    return math.copysign(58.47 + 288.28 * (-math.expm1(-abs(v) / 90.17)), v) if v else 0.0


def marker_objects(raw):
    import fitz

    with fitz.open(stream=raw, filetype="pdf") as doc:
        p = doc[3]
        if len(doc) != 6 or tuple(p.rect) != (0.0, 0.0, 612.0, 792.0):
            raise ValueError("source page geometry differs")
        d = p.get_drawings()
    if len(d) != 8677:
        raise ValueError("source path inventory differs")

    def axis(i, coord):
        o = d[i]
        if o["type"] != "f" or o["fill"] != (0.14900435507297516,) * 3:
            raise ValueError("source grid identity differs")
        r = o["rect"]
        if not (
            (r.width < 0.3 and r.height > 137)
            if coord == "x"
            else (r.height < 0.3 and r.width > 186)
        ):
            raise ValueError("source grid extent differs")
        return (r.x0 + r.x1) / 2 if coord == "x" else (r.y0 + r.y1) / 2

    x0, x1 = axis(25, "x"), axis(33, "x")  # -100,+100 deg/s
    y0, y1 = axis(34, "y"), axis(46, "y")  # -300,+300 permille
    if not (186 < x1 - x0 < 187 and 124 < y0 - y1 < 125):
        raise ValueError("source Fig3a axis registration differs")
    out = []
    for j, (temp, color) in enumerate(zip(TEMPERATURES, COLORS, strict=True)):
        legend = d[626 + 3 * j]
        if legend["fill"] != color or not 100 < legend["rect"].x0 < 102:
            raise ValueError("source legend color differs")
        # Actual plotted circular vector primitives, not lines or legend markers.
        objects = [
            d[i] for i in (*range(120 + 84 * j, 161 + 84 * j), *range(162 + 84 * j, 203 + 84 * j))
        ]
        for o in objects:
            r = o["rect"]
            if not (
                o["type"] == "f"
                and o["fill"] == color
                and len(o["items"]) == 4
                and all(i[0] == "c" for i in o["items"])
                and 1.55 < r.width < 1.66
                and 1.55 < r.height < 1.66
                and x0 < r.x0 < r.x1 < x1
                and d[24]["rect"].y0 < r.y0 < r.y1 < d[24]["rect"].y1
            ):
                raise ValueError("source marker primitive differs")
            v = axis_map((r.x0 + r.x1) / 2, x0, x1, (-100, 100))
            f = axis_map((r.y0 + r.y1) / 2, y0, y1, (-300, 300))
            vv = axis_box(r.x0, r.x1, x0, x1, (-100, 100))
            ff = axis_box(r.y0, r.y1, y0, y1, (-300, 300))
            out.append((temp, v, f, vv, ff))
    return out


def rel(a, b):
    return (a - b) / abs(b)


def rms(values):
    return math.sqrt(math.fsum(x * x for x in values) / len(values))


def interval_score(pred, obs):
    # Conservative independent box, absolute fractional error, no covariance assumed.
    a, b = pred
    c, d = obs
    if c <= 0 <= d:
        raise ValueError("unresolved observation sign")
    closest = max(0.0, a - d, c - b)
    furthest = max(abs(a - d), abs(b - c))
    return closest / max(abs(c), abs(d)), furthest / min(abs(c), abs(d)), closest == 0.0


def analyze(markers):
    compiled = load("gao")
    rows = []
    for T, v, f, vv, ff in markers:
        n = compiled.step(gao_features(v, T, 0.0), {})["outputs"]["friction_norm"]
        p = direct(v, T)
        gap = abs(n - p)
        if gap > 1e-10:
            raise ValueError("compiled zero-load Eq16 vs independent Eq9 differs")
        # Explicit numerical-domain mistakes: fixed Eq8 and rad/s value fed to degree/s.
        fixed = eq8(v)
        wrong_rad = direct(math.radians(v), T)
        interval = None
        if not vv[0] <= 0 <= vv[1] and not ff[0] <= 0 <= ff[1]:
            # Eq9 strictly increasing within either sign branch at these T.
            box = direct(vv[0], T), direct(vv[1], T)
            interval = interval_score(box, ff)
        rows.append(
            dict(
                T=T,
                positive=v > 0,
                gap=gap,
                center=rel(n, f),
                fixed=rel(fixed, f),
                wrong_rad=rel(wrong_rad, f),
                interval=interval,
            )
        )

    def aggregate(vals):
        bounded = [x["interval"] for x in vals if x["interval"] is not None]
        return dict(
            marker_count=len(vals),
            signed_positive=sum(x["positive"] for x in vals),
            center_rmspe=rms([x["center"] for x in vals]),
            center_max_abs_percent=100 * max(abs(x["center"]) for x in vals),
            temperature_independent_eq8_center_rmspe=rms([x["fixed"] for x in vals]),
            speed_radians_numeric_wrong_center_rmspe=rms([x["wrong_rad"] for x in vals]),
            bounded_marker_count=len(bounded),
            ambiguous_sign_excluded=len(vals) - len(bounded),
            bounded_overlap_count=sum(x[2] for x in bounded),
            bounded_rmspe_interval=[rms([x[j] for x in bounded]) for j in (0, 1)],
            bounded_subset_center_rmspe=rms(
                [x["center"] for x in vals if x["interval"] is not None]
            ),
            max_compiler_decimal_error_permille=max(x["gap"] for x in vals),
        )

    summary = [
        dict(
            temperature_c=T,
            all=aggregate([r for r in rows if r["T"] == T]),
            forward=aggregate([r for r in rows if r["T"] == T and r["positive"]]),
            reverse=aggregate([r for r in rows if r["T"] == T and not r["positive"]]),
        )
        for T in TEMPERATURES
    ]
    for bad in ((0.0, 15 + 273.15, 0.0), (0.0, 13.0, 0.0), (101.0, 15.0, 0.0)):
        try:
            gao_features(*bad)
        except ValueError:
            pass
        else:
            raise ValueError("source domain negative no longer rejects")
    return summary, aggregate(rows)


def run(pdf):
    raw = prior.source(pdf)
    for p, h in PINS.items():
        q = ROOT / p
        if q.resolve() != q or digest(q) != h:
            raise ValueError("reviewed source model differs")
    if digest(ROOT / NOTE) != NOTE_SHA:
        raise ValueError("reviewed Fig3a source note differs")
    markers = marker_objects(raw)
    if len(markers) != 492:
        raise ValueError("source marker inventory differs")
    groups, total = analyze(markers)
    return dict(
        doi=prior.DOI,
        source_pdf_sha256=prior.PDF_SHA,
        source_pdf_bytes=prior.PDF_BYTES,
        source_note_sha256=NOTE_SHA,
        runner_sha256=digest(Path(__file__)),
        runtime_pins=PINS,
        figure="3(a)",
        printed_page=3030,
        plotted_temperatures_c=list(TEMPERATURES),
        source_text_range_c=[14, 40],
        source_reported_rmspe_less_than=0.02512,
        marker_count=492,
        compiled_steps=492,
        total=total,
        by_temperature=groups,
        domain_negative_rejections=3,
        scope="same-data source vector marker display compatibility only, not raw fit",
        held_out=False,
        source_raw_data_recovered=False,
        original_numerical_acceptance=False,
        independent_hardware=False,
    )


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("usage: python -m benchmarks.classic_gao_fig3a_temperature PDF")
    print(json.dumps(run(Path(sys.argv[1])), indent=2, sort_keys=True, allow_nan=False))

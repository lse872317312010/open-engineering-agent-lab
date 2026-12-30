"""Briz Fig20 stationary-frame complex FRF, conditional slip and native audit."""

import argparse
import cmath
import hashlib
import json
import math
import os
import subprocess
import tempfile
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
PDF_SHA = "4a9eceec77308795d1db86506f5a90f2777018a0abeff42d375c64e1dd56aa10"
CORE_SHA = "093bd7a0374a262343661903f5908a4833d64a8906ba0d7c24ae35df684cbcae"
PRIOR_SHA = "bdae5b32360e05cc1432122217b3a16a994cc378ee89958aa3cbde1165fb953e"

# p824/PDFp8, 250dpi crop from (1000,100). Pre-reviewed bands isolate
# visible source curve ink from labels, axis, tick marks. (x, ylo, yhi).
PANELS = (
    (
        "classical",
        "magnitude",
        288,
        851,
        146,
        331,
        (
            (358, 280, 305),
            (429, 265, 285),
            (499, 235, 255),
            (605, 190, 246),
            (632, 170, 248),
            (640, 187, 252),
            (710, 265, 283),
            (781, 280, 305),
        ),
    ),
    (
        "classical",
        "phase_deg",
        288,
        851,
        384,
        568,
        (
            (358, 396, 410),
            (429, 405, 422),
            (499, 422, 439),
            (605, 483, 511),
            (632, 465, 526),
            (640, 510, 535),
            (710, 532, 548),
            (781, 543, 555),
        ),
    ),
    (
        "complex",
        "magnitude",
        287,
        848,
        684,
        868,
        (
            (357, 820, 844),
            (427, 804, 834),
            (497, 770, 815),
            (603, 740, 765),
            (630, 735, 788),
            (638, 742, 790),
            (708, 780, 820),
            (778, 808, 837),
        ),
    ),
    (
        "complex",
        "phase_deg",
        287,
        848,
        922,
        1106,
        (
            (357, 931, 948),
            (427, 933, 957),
            (497, 943, 978),
            (603, 989, 1050),
            (630, 997, 1066),
            (638, 1014, 1070),
            (708, 1057, 1087),
            (778, 1072, 1095),
        ),
    ),
)


def guard(pdf):
    p = Path(pdf)
    if p.resolve() != p.absolute() or not p.is_file() or p.stat().st_size != 255219:
        raise ValueError("wrong exact Briz source")
    if hashlib.sha256(p.read_bytes()).hexdigest() != PDF_SHA:
        raise ValueError("wrong exact Briz source")
    for name, sha in (
        ("src/oeal/multiphysics.py", CORE_SHA),
        ("benchmarks/classic_briz_induction_fig21.py", PRIOR_SHA),
    ):
        q = ROOT / name
        if q.resolve() != q or hashlib.sha256(q.read_bytes()).hexdigest() != sha:
            raise ValueError("reviewed core/prior model differs")


def source(pdf):
    guard(pdf)
    from PIL import Image

    with tempfile.TemporaryDirectory() as td:
        prefix = str(Path(td) / "fig")
        subprocess.run(
            ["pdftoppm", "-f", "8", "-l", "8", "-r", "250", "-png", str(pdf), prefix],
            check=True,
            capture_output=True,
        )
        im = np.asarray(Image.open(prefix + "-8.png").convert("L"))[100:1530, 1000:2125]
    rows = []
    for kind, quantity, x0, x1, y0, y1, points in PANELS:
        top, bottom = (1.5, 0) if quantity == "magnitude" else (90, -90)

        def frequency(x, x0=x0, x1=x1):
            return -800 + (x - x0) * 1600 / (x1 - x0)

        def value(y, top=top, bottom=bottom, y0=y0, y1=y1):
            return top + (y - y0) * (bottom - top) / (y1 - y0)

        for x, lo, hi in points:
            ys = np.flatnonzero((im[lo : hi + 1, x - 2 : x + 3] < 130).any(axis=1)) + lo
            if not len(ys) or min(ys) <= lo or max(ys) >= hi:
                raise ValueError("selected FRF source ink absent or band-censored")
            # Combined black ink span for three curves (not assigned to individual fe).
            rows.append(
                dict(
                    kind=kind,
                    quantity=quantity,
                    stationary_frequency_Hz=frequency(x),
                    frequency_box_Hz=[frequency(x - 2), frequency(x + 2)],
                    visible_union=[value(int(max(ys)) + 2), value(int(min(ys)) - 2)],
                    uppermost_ink_box=[value(int(min(ys)) + 2), value(int(min(ys)) - 2)],
                )
            )
    return rows


def parameters(kind, fe, slip):
    from benchmarks.classic_briz_induction_fig21 import BW, LM, LR, LS, RR, RS

    w = math.tau * fe
    wr = w - math.tau * slip
    kp = math.tau * BW * LS
    gain = kp * RS / LS + (1j * w * kp if kind == "complex" else 0.0)
    return RS, LS, LM, LR, RR, w, RR / LR - 1j * wr, kp, gain


def phasor(kind, fe, slip, fs, wrong_frame=False):
    """Independent scalar impedance elimination, dimensionally consistent Eq10."""
    rs, ls, lm, lr, rr, w, wbr, kp, gain = parameters(kind, fe, slip)
    s = 1j * math.tau * (fs if wrong_frame else fs - fe)
    flux_response = (lm / lr * rr) / (s + wbr + 1j * w)
    z = rs + ls * (s + 1j * w) - lm / lr * wbr * flux_response
    h = (kp * s + gain) / (s * (z + kp) + gain)
    # Integrator output reconstructed from voltage balance, including s=0.
    return np.array([h, flux_response * h, z * h - kp * (1 - h)], dtype=complex), s


def native(kind, fe, slip, fs, dt, zero_start=False, duration=0.02):
    """Native direct state equations; independent phasor is comparison and,
    except separately declared zero-start cases, initial periodic condition."""
    from oeal.multiphysics import rk4

    rs, ls, lm, lr, rr, w, wbr, kp, gain = parameters(kind, fe, slip)
    target, s = phasor(kind, fe, slip, fs)
    x = np.zeros(3, dtype=complex) if zero_start else target.copy()
    count = round(duration / dt)

    def rhs(t, state):
        i, flux, integ = state
        e = cmath.exp(s * t) - i
        voltage = kp * e + integ
        return np.array(
            [
                (voltage - (rs + 1j * w * ls) * i + lm / lr * wbr * flux) / ls,
                lm / lr * rr * i - (wbr + 1j * w) * flux,
                gain * e,
            ],
            dtype=complex,
        )

    err = 0.0
    for j in range(count):
        x = rk4(rhs, j * dt, x, dt)
        err = max(err, abs(x[0] - target[0] * cmath.exp(s * (j + 1) * dt)))
    h = x[0] * cmath.exp(-s * count * dt)
    return dict(
        native_steps=count,
        current_ratio=[float(h.real), float(h.imag)],
        max_current_error=float(err),
        terminal_current_error=float(abs(h - target[0])),
    )


def metric(h, quantity):
    return float(abs(h)) if quantity == "magnitude" else math.degrees(cmath.phase(h))


def report(pdf):
    rows = source(pdf)
    # Fixed-slip alternatives; no assumed source rated slip, no fitting.
    for row in rows:
        row["branches"] = []
        fs = row["stationary_frequency_Hz"]
        lo, hi = row["visible_union"]
        for slip in (0.0, 3.0, 6.0):
            for fe in (0.0, 60.0, 160.0):
                correct, _ = phasor(row["kind"], fe, slip, fs)
                wrong, _ = phasor(row["kind"], fe, slip, fs, True)
                val = metric(correct[0], row["quantity"])
                neg = metric(wrong[0], row["quantity"])
                row["branches"].append(
                    dict(
                        fe_Hz=fe,
                        assumed_slip_Hz=slip,
                        correct=val,
                        wrong_frame=neg,
                        inside_union=lo <= val <= hi,
                        wrong_inside_union=lo <= neg <= hi,
                    )
                )
    # Distinct upper curve near the classical high-fe spike. Broad union
    # overlap cannot establish amplitude match; sample numerical envelope
    # across the whole local frequency box (not a rigorous continuous bound).
    peak = next(
        a
        for a in rows
        if a["kind"] == "classical"
        and a["quantity"] == "magnitude"
        and 175 < a["stationary_frequency_Hz"] < 180
    )
    peak_cases = []
    for slip in (0.0, 3.0, 6.0):
        fs_values = np.linspace(*peak["frequency_box_Hz"], 101)
        values = [
            float(abs(phasor("classical", fe, slip, fs)[0][0]))
            for fe in (0.0, 60.0, 160.0)
            for fs in fs_values
        ]
        peak_cases.append(
            dict(
                assumed_slip_Hz=slip,
                sampled_frequency_points=101,
                predicted_sampled_max=max(values),
                source_top_box_overlap=bool(
                    peak["uppermost_ink_box"][0] <= max(values) <= peak["uppermost_ink_box"][1]
                ),
            )
        )
    native_cases = []
    # Representative held frequencies away from axis; execute both grids at
    # fixed slip 0,3,6 and all source operating frequencies.
    for kind in ("classical", "complex"):
        for fe in (0.0, 60.0, 160.0):
            for slip in (0.0, 3.0, 6.0):
                for fs in (-200.0, 180.0, 400.0):
                    a = native(kind, fe, slip, fs, 50e-6)
                    b = native(kind, fe, slip, fs, 25e-6)
                    native_cases.append(
                        dict(
                            kind=kind,
                            fe_Hz=fe,
                            assumed_slip_Hz=slip,
                            stationary_frequency_Hz=fs,
                            coarse=a,
                            fine=b,
                        )
                    )
    # Separate genuine zero-initial-state forcing, no phasor initialization.
    zero = []
    for kind in ("classical", "complex"):
        for slip in (0.0, 3.0, 6.0):
            a = native(kind, 160.0, slip, 180.0, 50e-6, True, 0.5)
            b = native(kind, 160.0, slip, 180.0, 25e-6, True, 0.5)
            zero.append(
                dict(
                    kind=kind,
                    fe_Hz=160.0,
                    assumed_slip_Hz=slip,
                    stationary_frequency_Hz=180.0,
                    duration_s=0.5,
                    coarse=a,
                    fine=b,
                )
            )
    return dict(
        source_sha256=PDF_SHA,
        doi="10.1109/28.845057",
        source_eq10_literal_dimension_issue=True,
        source_rated_slip_Hz=None,
        source_bandwidth_Hz=200,
        source_frequencies_Hz=[0, 60, 160],
        source_control_zero_multiplier_assumption=1.0,
        source_graph=rows,
        classical_peak_local=dict(
            frequency_box_Hz=peak["frequency_box_Hz"],
            uppermost_ink_box=peak["uppermost_ink_box"],
            branches=peak_cases,
        ),
        periodic_initial_native=native_cases,
        zero_initial_native=zero,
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

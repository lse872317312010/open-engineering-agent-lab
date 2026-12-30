"""Briz Fig21 source current-display and conditional 3-state induction model witness."""

import argparse
import hashlib
import json
import math
import os
import subprocess
import tempfile
from pathlib import Path

import numpy as np

SHA = "4a9eceec77308795d1db86506f5a90f2777018a0abeff42d375c64e1dd56aa10"
DOI = "10.1109/28.845057"
ROOT = Path(__file__).resolve().parents[1]
CORE_SHA = "093bd7a0374a262343661903f5908a4833d64a8906ba0d7c24ae35df684cbcae"
RS, LS, LM, LR, RR = 0.82, 0.0055, 0.148, 0.150, 0.36
FE, BW = 160.0, 200.0
# Crop exact 360 dpi p8 Fig21, x0 x1 command step x, y0 and y(-30).
PANELS = (
    ("classical", 0.5, 240, 484, 266, 160, 375),
    ("classical", 1.0, 613, 857, 639, 160, 375),
    ("classical", 2.0, 981, 1222, 1007, 160, 375),
    ("complex", 0.5, 238, 487, 264, 653, 870),
    ("complex", 1.0, 619, 868, 645, 653, 870),
    ("complex", 2.0, 995, 1244, 1021, 653, 870),
)
TIMES = (0.005, 0.01, 0.015, 0.02, 0.03, 0.04, 0.05, 0.06)


def guard(pdf):
    p = Path(pdf)
    if p.resolve() != p.absolute() or not p.is_file() or p.stat().st_size != 255219:
        raise ValueError("wrong Briz PDF")
    if hashlib.sha256(p.read_bytes()).hexdigest() != SHA:
        raise ValueError("wrong Briz PDF")


def core_guard():
    p = ROOT / "src/oeal/multiphysics.py"
    if p.resolve() != p or hashlib.sha256(p.read_bytes()).hexdigest() != CORE_SHA:
        raise ValueError("reviewed native core differs")


def read_source(pdf):
    guard(pdf)
    from PIL import Image

    with tempfile.TemporaryDirectory() as td:
        out = str(Path(td) / "fig")
        subprocess.run(
            ["pdftoppm", "-f", "8", "-l", "8", "-r", "360", "-png", str(pdf), out],
            check=True,
            capture_output=True,
        )
        im = np.asarray(Image.open(out + "-8.png").convert("L"))[2070:3150, 1450:2920]
        rows = []
        for kind, mult, x0, x1, step, y0, y30 in PANELS:
            points = []
            for t in TIMES:
                x = round(step + t * (x1 - x0) / 0.1)
                # These are visible ink unions: command and measured trace may
                # coincide; no fabricated separation or missing point fill.
                ys = (
                    np.flatnonzero(np.any(im[y0 - 3 : y30 - 8, x - 2 : x + 3] < 130, axis=1))
                    + y0
                    - 3
                )
                if not len(ys):
                    raise ValueError("source display support absent")
                high = -30 * (min(ys) - y0 - 2) / (y30 - y0)
                low = -30 * (max(ys) - y0 + 2) / (y30 - y0)
                clipped = bool(np.any(im[y30 - 10 : y30 - 8, x - 2 : x + 3] < 130))
                points.append(
                    dict(
                        time_after_step_s=t,
                        visible_union_A=[None if clipped else float(low), float(high)],
                        lower_axis_censored=clipped,
                    )
                )
            rows.append(dict(kind=kind, zero_multiplier=mult, points=points))
        return rows


def model(kind, mult, slip_Hz, dt=0.0001):
    """Conditional fixed rotor speed; perturbation about unspecified operating point."""
    from oeal.multiphysics import rk4

    w = math.tau * FE
    wr = w - math.tau * slip_Hz
    kp = math.tau * BW * LS
    ki = kp * mult * RS / LS
    gain = ki + (1j * w * kp if kind == "complex" else 0.0)
    wbr = RR / LR - 1j * wr
    # Eq10 printed j*we missing Lsigma in its impedance term. Use
    # dimensionally consistent LS*we from voltage = flux-rate relation;
    # literal unit-inconsistent branch is not physically evaluated.
    A = np.array(
        [
            [-(RS + 1j * w * LS + kp) / LS, LM / LR * wbr / LS, 1 / LS],
            [LM / LR * RR, -(wbr + 1j * w), 0],
            [-gain, 0, 0],
        ],
        dtype=complex,
    )
    B = np.array([kp / LS, 0, gain], dtype=complex) * (-25j)
    equilibrium = -np.linalg.solve(A, B)
    eig, V = np.linalg.eig(A)
    coef = np.linalg.solve(V, -equilibrium)
    x = np.zeros(3, dtype=complex)
    err = 0.0
    values = {}
    for i in range(round(0.07 / dt)):
        x = rk4(lambda t, s: A @ s + B, i * dt, x, dt)
        t = (i + 1) * dt
        ref = equilibrium + V @ (np.exp(eig * t) * coef)
        err = max(err, abs(x[0] - ref[0]))
        for target in TIMES:
            if abs(t - target) < dt / 3:
                values[target] = float(x[0].imag)
    return dict(
        slip_Hz=slip_Hz,
        values_A=[values[t] for t in TIMES],
        native_steps=round(0.07 / dt),
        independent_error_A=float(err),
        max_real_pole_rad_s=float(max(eig.real)),
    )


def report(pdf):
    core_guard()
    rows = read_source(pdf)
    for a in rows:
        a["branches"] = []
        for slip in (0.0, 3.0, 6.0):
            m = model(a["kind"], a["zero_multiplier"], slip)
            fine = model(a["kind"], a["zero_multiplier"], slip, 0.00005)
            m["fine_steps"] = fine["native_steps"]
            m["fine_independent_error_A"] = fine["independent_error_A"]
            m["visible_union_matches"] = sum(
                (p["visible_union_A"][0] is None or p["visible_union_A"][0] <= v)
                and v <= p["visible_union_A"][1]
                for p, v in zip(a["points"], m["values_A"], strict=True)
            )
            a["branches"].append(m)
    return dict(
        doi=DOI,
        source_sha256=SHA,
        core_sha256=CORE_SHA,
        source_eq10_literal_dimension_issue=True,
        source_rated_slip_Hz=None,
        conditional_command_q_A=-25,
        source_table2=dict(rs_prime_ohm=RS, Lsigma_H=LS, Lm_H=LM, Lr_H=LR, Rr_ohm=RR),
        rows=rows,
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
            mode="w", encoding="utf-8", dir=out.parent, prefix=".briz-fig21-", delete=False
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

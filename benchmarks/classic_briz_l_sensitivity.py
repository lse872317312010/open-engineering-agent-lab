"""Briz Fig14/15 analytical source plot robustness of inductance estimate."""

import argparse
import hashlib
import json
import math
import subprocess
import tempfile
from pathlib import Path

import numpy as np

from oeal.multiphysics import rk4

SHA = "4a9eceec77308795d1db86506f5a90f2777018a0abeff42d375c64e1dd56aa10"
R, L, BW, FE = 1.1, 0.0037, 200.0, 200.0
FREQ = (-600, -400, -200, 0, 100, 200, 250, 300, 650, 700)
# Exact local 180dpi page6 raster source graph calibration.
AXES = {
    "cross": ((925, 1331, 178, 312, 1.5, 0.0), (925, 1331, 350, 482, 90.0, -90.0)),
    "complex": ((934, 1339, 702, 836, 1.5, 0.0), (934, 1339, 875, 1007, 90.0, -90.0)),
}


def image(pdf):
    from PIL import Image

    with tempfile.TemporaryDirectory() as d:
        path = Path(d) / "fig"
        subprocess.run(
            ["pdftoppm", "-f", "6", "-l", "6", "-r", "180", "-png", str(pdf), str(path)],
            check=True,
            capture_output=True,
        )
        im = np.asarray(Image.open(f"{path}-6.png").convert("L"))
    if im.shape != (1980, 1530):
        raise ValueError("source raster geometry differs")
    return im


def algebra(kind, mult, branch, f):
    actual = L if branch == "estimate" else mult * L
    estimate = mult * L if branch == "estimate" else L
    omega = math.tau * FE
    kp = estimate * math.tau * BW
    ki = R * math.tau * BW
    s = 1j * math.tau * (f - FE)
    k = ki if kind == "cross" else complex(ki, omega * kp)
    decay = complex(R + kp, omega * (actual - estimate if kind == "cross" else actual))
    h = (kp * s + k) / (actual * s * s + decay * s + k)
    A = np.array([[-decay / actual, 1 / actual], [-k, 0]])
    B = np.array([kp / actual, k])
    return h, A, B, s


def native(A, B, s):
    sol = np.linalg.solve(s * np.eye(2) - A, B)
    x = np.array([sol.real, sol.imag]).ravel()
    dt = 5e-6

    def rhs(t, x):
        z = x[:2] + 1j * x[2:]
        dx = A @ z + B * np.exp(s * t)
        return np.array([dx.real, dx.imag]).ravel()

    err = 0.0
    for n in range(1000):
        x = rk4(rhs, n * dt, x, dt)
        zz = x[:2] + 1j * x[2:]
        err = max(err, abs(zz[0] - sol[0] * np.exp(s * (n + 1) * dt)))
    return sol[0], float(err)


def ink_distance(im, axes, f, v):
    x0, x1, y0, y1, top, bottom = axes
    x = int(round(x0 + (f + 800) * (x1 - x0) / 1600))
    y = y0 + (top - v) * (y1 - y0) / (top - bottom)
    # Exclude axes/ticks, not selecting a trace by computational prediction.
    pixels = np.flatnonzero(np.any(im[y0 + 4 : y1 - 3, x - 1 : x + 2] < 100, axis=1)) + y0 + 4
    if len(pixels) < 2:
        raise ValueError("source ink unavailable at selected column")
    return float(min(abs(pixels - y)))


def run(pdf):
    pdf = Path(pdf)
    if hashlib.sha256(pdf.read_bytes()).hexdigest() != SHA:
        raise ValueError("wrong PDF")
    im = image(pdf)
    rows = []
    for kind in ("cross", "complex"):
        for branch in ("estimate", "actual"):
            for mult in (0.8, 1.0, 1.2):
                checks = []
                for f in FREQ:
                    h, A, B, s = algebra(kind, mult, branch, f)
                    ref, err = native(A, B, s)
                    mag, phase = abs(h), np.angle(h, deg=True)
                    d1 = ink_distance(im, AXES[kind][0], f, mag)
                    d2 = ink_distance(im, AXES[kind][1], f, phase)
                    checks.append(
                        dict(
                            frequency_hz=f,
                            magnitude=float(mag),
                            phase_deg=float(phase),
                            nearest_unlabeled_mag_ink_px=d1,
                            nearest_unlabeled_phase_ink_px=d2,
                            independent_matrix_difference=float(abs(h - ref)),
                            native_max_current_error=err,
                            native_steps=1000,
                        )
                    )
                rows.append(dict(regulator=kind, branch=branch, multiplier=mult, checks=checks))
    # The source labels 1.2L upper, .8L lower in the high positive-frequency tail.
    # This order tests branch semantics separately from unlabeled trace geometry.
    order = []
    for kind in ("cross", "complex"):
        for branch in ("estimate", "actual"):
            low = algebra(kind, 0.8, branch, 700)[0]
            high = algebra(kind, 1.2, branch, 700)[0]
            order.append(
                dict(
                    regulator=kind,
                    branch=branch,
                    high_label_magnitude_greater=bool(abs(high) > abs(low)),
                    high_label_phase_greater=bool(np.angle(high) > np.angle(low)),
                )
            )
    sensitivity = []
    freq = np.arange(-800, 801)
    for kind in ("cross", "complex"):
        for mult in (0.8, 1.2):
            d = np.array(
                [
                    abs(
                        algebra(kind, mult, "estimate", f)[0] - algebra(kind, 1.0, "estimate", f)[0]
                    )
                    for f in freq
                ]
            )
            sensitivity.append(
                dict(
                    regulator=kind,
                    multiplier=mult,
                    peak_frequency_hz=int(freq[int(d.argmax())]),
                    peak_complex_change=float(d.max()),
                    mean_near_synchronous=float(d[(freq > 100) & (freq < 300)].mean()),
                    mean_near_stationary_dc=float(d[(freq > -100) & (freq < 100)].mean()),
                )
            )
    return dict(
        conditional_sensitivity=sensitivity,
        source_sha256=SHA,
        doi="10.1109/28.845057",
        source="Fig14/15 p822 source analytical FRF",
        source_parameters=dict(R_ohm=R, L_H=L, bw_Hz=BW, fe_Hz=FE),
        label_order=order,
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

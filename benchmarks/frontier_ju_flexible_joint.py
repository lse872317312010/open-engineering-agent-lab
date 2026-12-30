"""Ju et al. source Fig5 held peak audit with conditional prescribed joint-I speed."""

import argparse
import hashlib
import json
import math
import subprocess
import tempfile
from dataclasses import replace
from pathlib import Path

import numpy as np

from benchmarks.track_e.joint import ideal_joint
from oeal.multiphysics import joint_rhs, rk4

DOI = "10.3390/a11110189"
PDF_SHA = "49f258ac38da805e0bff8a3bce9a79caa214513715e25972995829428deefaba"
URL = "https://mdpi-res.com/d_attachment/algorithms/algorithms-11-00189/article_deploy/algorithms-11-00189.pdf"
K, C2, F2 = 0.00183, 5.65e-6, 0.00142
PRIOR_K = 0.002285
# Fig5a plot: 0..5s, 140..-20 rad/s tick anchors (240dpi).
X0, X5, Y140, YM20 = 340, 981, 1063, 1580
# Disjoint predefined search bands; no optimization against held-out peaks.
WINDOWS = (
    (0.1, 0.48),
    (0.7, 1.08),
    (1.29, 1.66),
    (1.88, 2.25),
    (2.47, 2.84),
    (3.05, 3.43),
    (3.64, 4.02),
    (4.22, 4.60),
)


def guard(pdf):
    p = Path(pdf)
    if p.resolve() != p.absolute() or not p.is_file() or p.stat().st_size != 3112839:
        raise ValueError("wrong Ju source")
    if hashlib.sha256(p.read_bytes()).hexdigest() != PDF_SHA:
        raise ValueError("wrong Ju source")


def blue(img, x, y):
    r, g, b = img.getpixel((x, y))
    return b > r + 55 and b > g + 55


def peak(img, lo, hi):
    left = round(X0 + (X5 - X0) * lo / 5)
    right = round(X0 + (X5 - X0) * hi / 5)
    pixels = [
        (x, y)
        for x in range(left, right + 1)
        for y in range(1090, 1420)
        if blue(img, x, y) and not (650 <= x <= 750 and 1137 <= y <= 1146)
    ]
    if not pixels:
        raise ValueError("no source peak")
    top = min(y for _, y in pixels)
    xs = [x for x, y in pixels if y <= top + 2]
    # Avoid a window-edge or legend-derived peak.
    if min(xs) <= left + 2 or max(xs) >= right - 2:
        raise ValueError("source peak clipped")

    def t(x):
        return 5 * (x - X0) / (X5 - X0)

    def v(y):
        return 140 - 160 * (y - Y140) / (YM20 - Y140)

    return dict(
        time_s=t((min(xs) + max(xs)) / 2),
        speed_rad_s=v(top + 1),
        time_box_s=[t(min(xs) - 2), t(max(xs) + 2)],
        speed_box_rad_s=[v(top + 4), v(top - 2)],
    )


def source(pdf):
    guard(pdf)
    from PIL import Image

    with tempfile.TemporaryDirectory() as td:
        out = str(Path(td) / "fig")
        subprocess.run(
            ["pdftoppm", "-f", "7", "-l", "7", "-r", "240", "-png", str(pdf), out],
            check=True,
            capture_output=True,
        )
        img = Image.open(out + "-07.png").convert("RGB")
        rows = [peak(img, a, b) for a, b in WINDOWS]
        # Fig4a blue fixed motor-side display plateau after start, before legend.
        v = [
            70 - 70 * (y - 313) / (831 - 313)
            for x in range(390, 960)
            for y in range(385, 430)
            if blue(img, x, y)
        ]
        # Fig5b residual panel blue ink; source visible signed error bounds.
        errors = [
            10 - 20 * (y - 1071) / (1597 - 1071)
            for x in range(1057, 1706)
            for y in range(1110, 1550)
            if blue(img, x, y)
        ]
        if not v or not errors:
            raise ValueError("source motor or residual display absent")
        return rows, float(np.median(v)), [min(errors), max(errors)]


def dynamics(jl, wm, v0, stiffness=K, dt=0.005, duration=4.25):
    """Prescribed motor motion in ratio-one equivalent coordinates, no inferred drive torque."""
    motor, joint = ideal_joint(1.0, jl, stiffness)  # unused clamped motor inertia
    joint = replace(joint, load_viscous_nms=C2)
    # At a speed maximum, acceleration zero. Positive speed uses constant f2.
    x = np.array([-(C2 * v0 + F2) / stiffness, v0])
    decay = C2 / (2 * jl)
    omega = math.sqrt(stiffness / jl - decay**2)

    def rhs(t, state):
        _, _, _, dv = joint_rhs([wm * t, wm, state[0], state[1]], motor, joint, 0.0, F2)
        return np.array([state[1], dv])

    times = [0.0]
    velocities = [v0]
    max_error = 0.0
    for n in range(round(duration / dt)):
        x = rk4(rhs, n * dt, x, dt)
        t = (n + 1) * dt
        ref = wm + (v0 - wm) * math.exp(-decay * t) * (
            math.cos(omega * t) + decay / omega * math.sin(omega * t)
        )
        max_error = max(max_error, abs(x[1] - ref))
        times.append(t)
        velocities.append(float(x[1]))
    return np.array(times), np.array(velocities), max_error


def report(pdf):
    rows, wm, errors = source(pdf)
    p = rows[1]["time_s"] - rows[0]["time_s"]
    wd = 2 * math.pi / p
    # Solve wd^2*J^2-K*J+C^2/4=0. Both branches retained.
    disc = math.sqrt(K * K - wd * wd * C2 * C2)
    jl = (K + disc) / (2 * wd * wd)
    small = C2 * C2 / (2 * (K + disc))
    comparison = []
    for label, j, ks in (("large_inertia", jl, K), ("prior_stiffness", jl, PRIOR_K)):
        ts, vs, err = dynamics(j, wm, rows[0]["speed_rad_s"], ks)
        _, _, fine = dynamics(j, wm, rows[0]["speed_rad_s"], ks, 0.0025)
        for r in rows[2:]:
            t = r["time_s"] - rows[0]["time_s"]
            i = int(np.argmin(abs(ts - t)))
            r.setdefault("predictions", {})[label] = dict(
                speed_rad_s=float(vs[i]),
                center_inside_box=bool(r["speed_box_rad_s"][0] <= vs[i] <= r["speed_box_rad_s"][1]),
            )
        comparison.append(
            dict(
                branch=label,
                inertia_kg_m2=j,
                stiffness_Nm_rad=ks,
                native_steps=850,
                fine_steps=1700,
                native_error_rad_s=err,
                fine_error_rad_s=fine,
                held_inside=sum(r["predictions"][label]["center_inside_box"] for r in rows[2:]),
            )
        )
    # small root has radically different decay and discrete stiffness, not a valid unique ID.
    return dict(
        doi=DOI,
        source_sha256=PDF_SHA,
        source_url=URL,
        source_K=K,
        source_C2=C2,
        source_F2=F2,
        source_prior_K=PRIOR_K,
        source_motor_plateau_rad_s=wm,
        source_fig5b_residual_center_ink_rad_s=errors,
        calibration_period_s=p,
        conditional_inertia_roots_kg_m2=[small, jl],
        decay_per_s=[C2 / (2 * small), C2 / (2 * jl)],
        source_second_to_first_excess_ratio=(rows[1]["speed_rad_s"] - wm)
        / (rows[0]["speed_rad_s"] - wm),
        small_root_second_to_first_excess_ratio=math.exp(-C2 * p / (2 * small)),
        large_root_second_to_first_excess_ratio=math.exp(-C2 * p / (2 * jl)),
        source_fig5a_peaks=rows,
        branch_results=comparison,
        original_scientific_acceptance=False,
        hardware_acceptance=False,
    )


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--pdf", type=Path, required=True)
    p.add_argument("--output", type=Path, required=True)
    a = p.parse_args()
    a.output.write_text(json.dumps(report(a.pdf), sort_keys=True, indent=2, allow_nan=False) + "\n")


if __name__ == "__main__":
    main()

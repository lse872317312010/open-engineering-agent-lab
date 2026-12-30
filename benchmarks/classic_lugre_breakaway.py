"""LuGre original Fig4 force ramp: breakaway detector sensitivity."""

import argparse
import hashlib
import json
import math
import subprocess
import tempfile
from pathlib import Path

import numpy as np

from benchmarks.classic_lugre_velocity import VS, Z, friction
from benchmarks.classic_paper_components import load, lugre_features
from oeal.multiphysics import rk4

SHA = "f9916aa030348ae2eb2a42b29b05b179f9a89a8eda47881f7ef26136fe5cfc7a"
# Original Fig4 rendered crop x75:525, y475:838 at 150dpi, doubled coordinates.
# Sloped printed axes calibrated from origin (0,.9), (50,.9), (0,1.5).
MARKS = (
    (87, 193),
    (118, 249),
    (181, 331),
    (258, 404),
    (304, 441),
    (365, 480),
    (440, 522),
    (516, 552),
    (576, 570),
    (666, 571),
    (756, 572),
    (816, 571),
)
THRESHOLDS = (0.1, 0.5, 1.0, 2.0)


def read_source(pdf):
    from PIL import Image

    with tempfile.TemporaryDirectory() as d:
        prefix = Path(d) / "fig"
        subprocess.run(
            ["pdftoppm", "-f", "6", "-l", "6", "-r", "150", "-png", str(pdf), str(prefix)],
            capture_output=True,
            check=True,
        )
        im = Image.open(f"{prefix}-6.png").convert("L")
        if im.size != (1240, 1754):
            raise ValueError("source raster geometry differs")
        crop = np.asarray(im.crop((75, 475, 525, 838)).resize((900, 726)))
    origin = np.array([66.0, 683.0])
    A = np.column_stack(
        ((np.array([816.0, 670.0]) - origin) / 50, (np.array([55.0, 90.0]) - origin) / 0.6)
    )
    rows = []
    for x, y in MARKS:
        patch = crop[y - 8 : y + 9, x - 8 : x + 9]
        if np.count_nonzero(patch < 130) < 8:
            raise ValueError("source marker visibility differs")
        rate, fo = np.linalg.solve(A, np.array([x, y]) - origin)
        force = fo + 0.9
        rows.append(
            dict(
                marker_xy=[x, y],
                source_rate_N_s=float(rate),
                source_rate_interval_N_s=[float(rate - 0.3), float(rate + 0.3)],
                source_force_N=float(force),
                source_force_interval_N=[float(force - 0.012), float(force + 0.012)],
            )
        )
    return rows


def solve(rate, dt):
    x = np.zeros(2)  # source initial state not specified; declare zero.
    states = [x.copy()]
    times = [0.0]

    def rhs(t, x):
        dz, F = friction(x[0], x[1])
        return np.array([rate * t - F, dz])

    for k in range(math.ceil(2.5 / rate / dt)):
        x = rk4(rhs, k * dt, x, dt)
        states.append(x.copy())
        times.append((k + 1) * dt)
        if x[0] >= 3 * VS:
            break
    states = np.array(states)
    time = np.array(times)
    if states[-1, 0] < 3 * VS:
        raise ValueError("source ramp never reached declared stop threshold")
    values = np.array([friction(v, z)[1] for v, z in states])

    # Replace final overshoot with linear event interpolation on native grid.
    def event(thr):
        i = int(np.flatnonzero(states[:, 0] >= thr * VS)[0])
        alpha = (thr * VS - states[i - 1, 0]) / (states[i, 0] - states[i - 1, 0])
        t = time[i - 1] + alpha * (time[i] - time[i - 1])
        st = (1 - alpha) * states[i - 1] + alpha * states[i]
        return dict(time_s=float(t), force_N=float(friction(*st)[1]), applied_N=float(rate * t))

    peak = int(np.argmax(values[:-1]))
    return (
        dict(
            dt_s=dt,
            native_steps=len(time) - 1,
            peak_force_N=float(values[peak]),
            peak_velocity_m_s=float(states[peak, 0]),
            peak_z_m=float(states[peak, 1]),
            thresholds=[dict(threshold_vs=thr, **event(thr)) for thr in THRESHOLDS],
            stop=event(3.0),
        ),
        time,
        states,
    )


def independent(rate, time, native):
    from scipy.integrate import solve_ivp

    def force(v, z):
        # independent source Eq1,3,4 implementation in scaled bristle coordinates
        zd = 1e5 * v - abs(v) * 1e5 * z / (1 + 0.5 * math.exp(-((1000 * v) ** 2)))
        return zd, z + math.sqrt(1e5) * zd / 1e5 + 0.4 * v

    def rhs(t, x):
        dz, f = force(*x)
        return [rate * t - f, dz]

    def stop(_, x):
        return x[0] - 0.003

    stop.terminal = True
    sol = solve_ivp(
        rhs,
        (0.0, 2.5 / rate),
        [0.0, 0.0],
        rtol=1e-11,
        atol=1e-13,
        method="DOP853",
        events=stop,
        dense_output=True,
        max_step=0.001,
    )
    if not sol.success or not len(sol.t_events[0]):
        raise ValueError("reference event missing")
    valid = time <= sol.t[-1]
    ref = sol.sol(time[valid]).T
    e = np.max(abs(ref - native[valid] * np.array([1.0, 1e5])), axis=0)
    peak = max(force(*x)[1] for x in ref)
    return dict(
        max_v_error_m_s=float(e[0]),
        max_scaled_bristle_error_N=float(e[1]),
        reference_grid_peak_N=float(peak),
    )


def run(pdf):
    pdf = Path(pdf)
    if hashlib.sha256(pdf.read_bytes()).hexdigest() != SHA:
        raise ValueError("wrong PDF")
    model = load("lugre")
    rows = []
    for a in read_source(pdf):
        rate = a["source_rate_N_s"]
        coarse, _, _ = solve(rate, 1e-4)
        fine, t, x = solve(rate, 5e-5)
        ref = independent(rate, t, x)
        generated = (
            1.5
            * model.step(lugre_features(fine["peak_velocity_m_s"]), {"zn": fine["peak_z_m"] / Z})[
                "outputs"
            ]["force_norm"]
        )
        lo, hi = a["source_force_interval_N"]
        a.update(
            coarse=coarse,
            fine=fine,
            reference=ref,
            compiler_peak_force_error_N=abs(generated - fine["peak_force_N"]),
            peak_interval_match=bool(lo <= fine["peak_force_N"] <= hi),
            threshold_interval_match=[bool(lo <= v["force_N"] <= hi) for v in fine["thresholds"]],
        )
        rows.append(a)
    return dict(
        source_sha256=SHA,
        doi="10.1109/9.376053",
        source="Fig4 p422 ramp simulation",
        excluded_low_rate_near_axis_markers=3,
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

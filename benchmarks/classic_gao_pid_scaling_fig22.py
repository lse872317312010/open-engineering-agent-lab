"""Gao ACC 2003 Example 2.1: PID scaling, source Fig2.2 and loop margins."""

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
PDF_SHA = "c0c5c00c4618ad30c16d5a1b217e4089aa1a1176638a82ed44c5e1821b1ee030"
CORE_SHA = "093bd7a0374a262343661903f5908a4833d64a8906ba0d7c24ae35df684cbcae"
# Reviewed original color plot panel: crop from p2 250dpi; source simulation.
# (quantity, vertical extent, graph zero/baseline pixel, units/pixel,
#  selected original blue columns, selected scaled dashed green columns)
PANELS = (
    ("position", (445, 535), 535, 1 / 90, (151, 167, 199, 231, 262), (141, 145, 148, 154)),
    (
        "zoom_position",
        (565, 654),
        570,
        0.015 / 79,
        (326, 390, 454, 517, 645, 708),
        (154, 160, 167, 173, 186),
    ),
    ("control", (684, 774), 774, 3 / 90, (151, 167, 199, 231, 262, 326), (141, 145, 148, 151, 154)),
)


def guard(pdf):
    p = Path(pdf)
    if p.resolve() != p.absolute() or not p.is_file() or p.stat().st_size != 159872:
        raise ValueError("wrong source")
    if hashlib.sha256(p.read_bytes()).hexdigest() != PDF_SHA:
        raise ValueError("wrong source")
    core = ROOT / "src/oeal/multiphysics.py"
    if core.resolve() != core or hashlib.sha256(core.read_bytes()).hexdigest() != CORE_SHA:
        raise ValueError("reviewed core differs")


def source(pdf):
    guard(pdf)
    from PIL import Image

    with tempfile.TemporaryDirectory() as td:
        prefix = str(Path(td) / "page")
        subprocess.run(
            ["pdftoppm", "-f", "2", "-l", "2", "-r", "250", "-png", str(pdf), prefix],
            check=True,
            capture_output=True,
        )
        im = np.asarray(Image.open(prefix + "-2.png").convert("RGB"))[800:2050, 1100:2100].astype(
            int
        )
    blue = (im[:, :, 2] - im[:, :, 0] > 30) & (im[:, :, 2] - im[:, :, 1] > 30)
    green = (im[:, :, 1] - im[:, :, 0] > 20) & (im[:, :, 1] - im[:, :, 2] > 20)
    out = []
    for quantity, (lo, hi), zero, scale, bx, gx in PANELS:
        level = 1 if quantity == "zoom_position" else 0
        for label, mask, xs in (("original", blue, bx), ("scaled", green, gx)):
            for x in xs:
                ys = np.where(mask[lo : hi + 1, x - 2 : x + 3].any(axis=1))[0] + lo
                if len(ys) == 0:
                    raise ValueError("selected source color absent")
                # Interval envelopes colored ink in +/-2 columns, add two rows.
                # No interpolation over absent green dashes or source curves.
                out.append(
                    dict(
                        panel=quantity,
                        curve=label,
                        time_s=(x - 135) * 10 / 637,
                        time_box_s=[(x - 2 - 135) * 10 / 637, (x + 2 - 135) * 10 / 637],
                        value_box=[
                            level + (zero - int(max(ys)) - 2) * scale,
                            level + (zero - int(min(ys)) + 2) * scale,
                        ],
                    )
                )
    return out


def margins():
    # |L(jw)|=1 iff x=w^2 solves x^3-5x^2-4x-1=0; one positive root.
    lo, hi = 0.0, 10.0
    for _ in range(60):
        x = (lo + hi) / 2
        if x**3 - 5 * x * x - 4 * x - 1 > 0:
            hi = x
        else:
            lo = x
    w = math.sqrt((lo + hi) / 2)
    s = 1j * w
    loop = (1 + 3 * s + 2 * s * s) / (s * (s * s + s + 1))
    # Im numerator*conjugate(denominator) = -w*(1+2*w^4)<0 for w>0,
    # no finite negative-real crossover, hence infinite gain margin.
    return dict(
        original_cross_rad_s=w,
        scaled_cross_rad_s=10 * w,
        phase_margin_deg=180 + math.degrees(cmath.phase(loop)),
        gain_margin_infinite=True,
    )


def exact(t, kick):
    # D=s^3+3s^2+4s+1, let s=z-1: z^3+z-1.
    def cbrt(x):
        return math.copysign(abs(x) ** (1 / 3), x)

    z = cbrt(0.5 + math.sqrt(0.25 + 1 / 27)) + cbrt(0.5 - math.sqrt(0.25 + 1 / 27))
    p = (
        z - 1,
        -1 - z / 2 + 1j * math.sqrt(1 + 3 * z * z / 4),
        -1 - z / 2 - 1j * math.sqrt(1 + 3 * z * z / 4),
    )
    # Laplace residue from PID derivative-on-measurement numerator 3s+1;
    # ideal derivative on reference includes 2s^2, a unit-step impulse.
    a = [((kick * q * q + 3 * q + 1) / (q * (3 * q * q + 6 * q + 4))) * cmath.exp(q * t) for q in p]
    return np.array(
        [1 + sum(a).real, 1 + sum(b * (q * q + q + 1) for b, q in zip(a, p, strict=True)).real]
    )


def native(times, omega, gains, kick, dt):
    from oeal.multiphysics import rk4

    kp, ki, kd = gains
    # Plant Gp(s)=1/((s/omega)^2+s/omega+1), kick impulse area=kd.
    state = np.array([0.0, omega * omega * kd if kick else 0.0, 0.0])
    t = 0.0
    count = 0
    out = []

    def control(x):
        y, v, i = x
        return kp * (1 - y) - kd * v + ki * i

    def rhs(t, x):
        y, v, _ = x
        return np.array([v, omega * omega * (control(x) - y) - omega * v, 1 - y])

    for target in times:
        while t < target - 1e-13:
            h = min(dt / omega, target - t)
            state = rk4(rhs, t, state, h)
            t += h
            count += 1
        out.append([float(state[0]), float(control(state))])
    return np.array(out), count


def report(pdf):
    rows = source(pdf)
    outputs = []
    common = np.arange(0.01, 10.001, 0.01)
    normalized = {}
    for label, omega, gains, kick, curve in (
        ("original_measurement_d", 1, (3, 1, 2), False, "original"),
        ("scaled_measurement_d", 10, (3, 10, 0.2), False, "scaled"),
        ("original_reference_kick", 1, (3, 1, 2), True, "original"),
        ("scaled_reference_kick", 10, (3, 10, 0.2), True, "scaled"),
        ("scaled_unscaled_gains", 10, (3, 1, 2), False, "scaled"),
    ):
        selected = [a for a in rows if a["curve"] == curve]
        times = np.array(sorted(set([a["time_s"] for a in selected] + list(common / omega))))
        coarse, n1 = native(times, omega, gains, kick, 0.002)
        fine, n2 = native(times, omega, gains, kick, 0.001)
        normalized[label] = fine[np.searchsorted(times, common / omega)]
        independent = None
        if label != "scaled_unscaled_gains":
            ref = np.array([exact(t * omega, 2 if kick else 0) for t in times])
            independent = [float(np.max(abs(coarse - ref))), float(np.max(abs(fine - ref)))]
        for a in selected:
            ix = int(np.searchsorted(times, a["time_s"]))
            v = float(fine[ix, 1 if a["panel"] == "control" else 0])
            a.setdefault("predictions", {})[label] = dict(
                value=v, center_in_ink_box=a["value_box"][0] <= v <= a["value_box"][1]
            )
        outputs.append(
            dict(
                branch=label,
                steps=[n1, n2],
                independent_max_error=independent,
                grid_max_difference=float(np.max(abs(coarse - fine))),
                selected_source_matches=sum(
                    a["predictions"][label]["center_in_ink_box"] for a in selected
                ),
                selected_source_count=len(selected),
            )
        )
    return dict(
        source_sha256=PDF_SHA,
        classic_id="2.3",
        source_simulation=True,
        source_clock=None,
        source_derivative_implementation=None,
        source_reported_margins=dict(
            original_cross_rad_s=2.3935,
            scaled_cross_rad_s=23.935,
            phase_margin_deg=82.372,
            gain_margin_infinite=True,
        ),
        analytic_margins=margins(),
        normalized_grid_pairs=len(common),
        normalized_measurement_d_max_difference=float(
            np.max(abs(normalized["original_measurement_d"] - normalized["scaled_measurement_d"]))
        ),
        normalized_unscaled_gains_max_difference=float(
            np.max(abs(normalized["original_measurement_d"] - normalized["scaled_unscaled_gains"]))
        ),
        source_graph=rows,
        branches=outputs,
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
    args = p.parse_args()
    publish(args.pdf, args.output)


if __name__ == "__main__":
    main()

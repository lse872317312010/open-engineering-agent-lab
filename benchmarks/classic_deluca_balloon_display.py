"""Source residual/velocity display audit, not physical contact energy or safety validation."""

import argparse
import hashlib
import json
import math
import os
import subprocess
import tempfile
from pathlib import Path

import numpy as np

SHA = "af39f2424cf90ab87cebc397d0f8c6c6954b5feb2f98eac0bb3d4f08b3f424db"
DOI = "10.1109/IROS.2006.282053"
ROOT = Path(__file__).resolve().parents[1]
CORE_SHA = "093bd7a0374a262343661903f5908a4833d64a8906ba0d7c24ae35df684cbcae"
# In exact 240dpi page7; x0,x1,tmax,y top,bottom,value top,bottom.
AXES = {
    "slow_r": (252, 923, 1.5, 226, 755, 40, -5),
    "fast_r": (1136, 1807, 1.5, 226, 755, 40, -10),
    "slow_v": (259, 929, 1.5, 1003, 1530, 20, -50),
    "fast_v": (1140, 1810, 1.5, 995, 1524, 150, -150),
}
COLORS = ("magenta", "yellow", "green")


def guard(pdf):
    p = Path(pdf)
    if p.resolve() != p.absolute() or not p.is_file() or p.stat().st_size != 1168436:
        raise ValueError("wrong De Luca source")
    if hashlib.sha256(p.read_bytes()).hexdigest() != SHA:
        raise ValueError("wrong De Luca source")


def core_guard():
    p = ROOT / "src/oeal/multiphysics.py"
    if p.resolve() != p or hashlib.sha256(p.read_bytes()).hexdigest() != CORE_SHA:
        raise ValueError("reviewed native reference core differs")


def color_mask(im, color):
    r, g, b = [im[:, :, k].astype(int) for k in range(3)]
    if color == "magenta":
        return (r > g + 60) & (b > g + 60)
    if color == "yellow":
        return (r > b + 60) & (g > b + 60)
    if color == "green":
        return (g > r + 60) & (g > b + 60)
    raise ValueError("unknown color")


def affine(y, top, bottom, upper, lower):
    return upper - (upper - lower) * (y - top) / (bottom - top)


def band(mask, axis, t):
    x0, x1, tm, top, bottom, upper, lower = axis
    x = round(x0 + (x1 - x0) * t / tm)
    hit = np.flatnonzero(np.any(mask[top + 2 : bottom - 2, x - 3 : x + 4], axis=1)) + top + 2
    if not len(hit):
        return None
    center = affine(float(np.median(hit)), top, bottom, upper, lower)
    vals = [
        affine(y, tt, bb, upper, lower)
        for y in (min(hit) - 1.5, max(hit) + 1.5)
        for tt in (top - 1, top + 1)
        for bb in (bottom - 1, bottom + 1)
    ]
    return center, min(vals), max(vals)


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
        a = np.asarray(Image.open(out + "-7.png").convert("RGB"))
        return {c: color_mask(a, c) for c in COLORS}


def integrate(a, b, dt):
    """Product of two independent graphical linear interpolation candidates."""
    from oeal.multiphysics import rk4

    r0, v0 = a
    r1, v1 = b
    scale = math.pi / 180
    exact = scale * dt * (2 * r0 * v0 + r0 * v1 + r1 * v0 + 2 * r1 * v1) / 6

    def rhs(t, x):
        u = t / dt
        return np.array([scale * (r0 + u * (r1 - r0)) * (v0 + u * (v1 - v0))])

    native = float(rk4(rhs, 0.0, np.array([0.0]), dt)[0])
    return native, abs(native - exact)


def report(pdf):
    core_guard()
    masks = source(pdf)
    rows = []
    for speed in ("slow", "fast"):
        for color in COLORS:
            ar, av = AXES[speed + "_r"], AXES[speed + "_v"]
            # Predeclared 0.45..1.00s, avoid both legends at later x.
            times = [0.45 + 0.005 * i for i in range(111)]
            rs = [band(masks[color], ar, t) for t in times]
            vs = [band(masks[color], av, t) for t in times]
            r = [x for x in rs if x is not None]
            v = [x for x in vs if x is not None]
            if len(r) < 50 or len(v) < 50:
                raise ValueError("insufficient source display support")
            total = 0.0
            maxerr = 0.0
            count = 0
            for a, b, c, d in zip(rs[:-1], vs[:-1], rs[1:], vs[1:], strict=True):
                if any(q is None for q in (a, b, c, d)):
                    continue
                val, err = integrate((a[0], b[0]), (c[0], d[0]), 0.005)
                total += val
                maxerr = max(maxerr, err)
                count += 1
            rows.append(
                dict(
                    speed=speed,
                    color=color,
                    strategy={"magenta": 0, "yellow": 2, "green": 3}[color],
                    residual_support=len(r),
                    velocity_support=len(v),
                    residual_peak_center_Nm=max(x[0] for x in r),
                    residual_peak_box_Nm=[max(x[1] for x in r), max(x[2] for x in r)],
                    reverse_velocity_min_center_deg_s=min(x[0] for x in v),
                    reverse_velocity_min_box_deg_s=[min(x[1] for x in v), min(x[2] for x in v)],
                    supported_proxy_intervals=count,
                    residual_velocity_signed_proxy=total,
                    independent_integral_max_error=maxerr,
                )
            )
    return dict(
        doi=DOI,
        source_sha256=SHA,
        core_sha256=CORE_SHA,
        source_scope="Fig3-6 balloon residual and velocity visible display; not contact work",
        source_KI_per_s=25,
        nominal_residual_filter_time_s=0.04,
        rows=rows,
        original_scientific_acceptance=False,
        hardware_acceptance=False,
    )


def publish(pdf, out):
    out = Path(out).absolute()
    if out.resolve() != out or out.exists() or out.is_symlink():
        raise FileExistsError("fresh unlinked output required")
    raw = json.dumps(report(pdf), sort_keys=True, indent=2, allow_nan=False) + "\n"
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w", encoding="utf-8", dir=out.parent, prefix=".deluca-", delete=False
        ) as f:
            temporary = Path(f.name)
            f.write(raw)
            f.flush()
            os.fsync(f.fileno())
        os.link(temporary, out)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--pdf", required=True, type=Path)
    p.add_argument("--output", required=True, type=Path)
    a = p.parse_args()
    publish(a.pdf, a.output)


if __name__ == "__main__":
    main()

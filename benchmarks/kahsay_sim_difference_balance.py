"""Kahsay Fig9e/f and Fig10e/f conditional source difference momentum audit."""

import argparse
import hashlib
import itertools
import json
import subprocess
import tempfile
from pathlib import Path

import numpy as np

from benchmarks.track_e import kahsay
from benchmarks.track_e.joint import ideal_joint
from oeal.multiphysics import joint_rhs

SHA = "26914bffd78daa5ec7837e430ae8458cb72184c2aea5be4de000261f25fc17a2"
# x origin/end (3s), y zero and positive reference tick, tick units.
CAL = (
    (138, 597, 258.5, 185, 0.02),
    (138, 597, 248.5, 116, 0.05),
    (121, 597, 177.0, 62, 0.5),
    (121, 597, 222.0, 129.5, 0.5),
)
PAGES = (4, 5, 10, 11)
# Avoid labels in original plots; retain unsupported cross-column windows.
WINDOWS = ((0.025, 0.095), (1.52, 1.65))


def read_source(pdf):
    if hashlib.sha256(Path(pdf).read_bytes()).hexdigest() != SHA:
        raise ValueError("wrong original Kahsay PDF")
    from PIL import Image

    with tempfile.TemporaryDirectory() as d:
        prefix = Path(d) / "fig"
        subprocess.run(
            ["pdfimages", "-f", "16", "-l", "17", "-png", str(pdf), str(prefix)],
            check=True,
            capture_output=True,
        )
        images = [
            np.asarray(Image.open(f"{prefix}-{i:03}.png").convert("RGB")).astype(np.int16)
            for i in PAGES
        ]
    if any(a.shape != (495, 660, 3) for a in images):
        raise ValueError("original raster geometry differs")
    return images


def trace_box(image, cal, color, t):
    x0, x3, y0, y1, tick = cal
    x = x0 + (x3 - x0) * t / 3
    left, right = round(x) - 2, round(x) + 2
    band = image[37:407, left : right + 1, :]
    red, green, blue = band.transpose(2, 0, 1)
    chan, other = (
        (red, np.maximum(green, blue)) if color == "red" else (blue, np.maximum(red, green))
    )
    yy = np.flatnonzero(np.any((chan > 140) & (chan - other > 70), axis=1)) + 37
    if not len(yy):
        return None
    vals = [
        (zero - y) * tick / (zero - label)
        for zero, label, y in itertools.product(
            (y0 - 1, y0 + 1), (y1 - 1, y1 + 1), (float(min(yy)) - 2, float(max(yy)) + 2)
        )
    ]
    return min(vals), max(vals)


def interval_integral(box, t):
    return np.trapezoid(box[:, 0], t), np.trapezoid(box[:, 1], t)


def audit(pdf):
    images = read_source(pdf)
    rows = []
    for color, t2 in (("red", 0.855), ("blue", 0.285)):
        for window in WINDOWS:
            t = np.linspace(*window, 101)
            values = [
                [trace_box(im, cal, color, float(x)) for x in t]
                for im, cal in zip(images, CAL, strict=True)
            ]
            support = [sum(v is not None for v in seq) for seq in values]
            row = dict(color=color, t2_s=t2, window_s=list(window), support=support)
            if min(support) != len(t):
                row.update(status="unreadable_or_occluded")
                rows.append(row)
                continue
            w1, w2, me, ms = np.array(values)

            # The difference of two solutions of Eq1 under identical load obeys this same
            # normalized linear mechanical system; both global difference signs equivalent.
            # Do not assume the shaft plotted output is necessarily physical.
            def sub(a, b):
                return np.column_stack((a[:, 0] - b[:, 1], a[:, 1] - b[:, 0]))

            def delta(a):
                return [float(a[-1, 0] - a[0, 1]), float(a[-1, 1] - a[0, 0])]

            ports = (sub(me, ms) / kahsay.T1, ms / t2, sub(w1, w2) / kahsay.TC)
            lhs = [delta(a) for a in (w1, w2, ms)]
            rhs = [list(map(float, interval_integral(a, t))) for a in ports]
            overlap = [a[0] <= b[1] and a[1] >= b[0] for a, b in zip(lhs, rhs, strict=True)]
            # Independent use of native mechanics on source-display midpoint snapshots.
            # This is not an evolved trajectory or author simulation.
            motor, joint = ideal_joint(kahsay.T1, t2, 1 / kahsay.TC)
            center = np.array(values).mean(axis=2).T
            native = []
            for wm, wl, mt, st in center:
                state = np.array([st * kahsay.TC, wm, 0.0, wl])
                dyn = joint_rhs(state, motor, joint, mt, 0.0)
                native.append([dyn[1], dyn[3], (dyn[0] - dyn[2]) / kahsay.TC])
            native = np.array(native)
            independent = np.array(ports).mean(axis=2).T
            native_integral = np.trapezoid(native, t, axis=0)
            ref_integral = np.trapezoid(independent, t, axis=0)
            wrong_load_rhs = [-rhs[1][1], -rhs[1][0]]
            other_t2 = 0.285 if color == "red" else 0.855
            wrong_t2_rhs = [v * t2 / other_t2 for v in rhs[1]]
            row.update(
                status="conditional_display_balance",
                observed_change_box=lhs,
                wrong_load_port_sign_overlap=lhs[1][0] <= wrong_load_rhs[1]
                and lhs[1][1] >= wrong_load_rhs[0],
                swapped_inertia_overlap=lhs[1][0] <= wrong_t2_rhs[1]
                and lhs[1][1] >= wrong_t2_rhs[0],
                integrated_rhs_box=rhs,
                overlap=overlap,
                observed_change_center=[float(a[-1] - a[0]) for a in center.T[[0, 1, 3]]],
                integrated_rhs_center=ref_integral.tolist(),
                max_native_rhs_error=float(np.max(np.abs(native - independent))),
                max_native_integral_error=float(np.max(np.abs(native_integral - ref_integral))),
            )
            rows.append(row)
    return dict(
        doi=kahsay.DOI,
        source_sha256=SHA,
        rows=rows,
        source="Fig9e/f Fig10e/f original simulation difference rasters, Eq1 Table6",
        snapshot_checks=sum(
            a["support"][0] for a in rows if a["status"] == "conditional_display_balance"
        ),
        excluded_color="black: curve and black label/axis indistinguishable by color mask",
        original_scientific_acceptance=False,
        hardware_acceptance=False,
    )


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--pdf", type=Path, required=True)
    p.add_argument("--output", type=Path, required=True)
    args = p.parse_args()
    args.output.write_text(
        json.dumps(audit(args.pdf), indent=2, sort_keys=True, allow_nan=False) + "\n"
    )


if __name__ == "__main__":
    main()

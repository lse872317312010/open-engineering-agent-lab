"""Kircanski Fig13 friction residual: reflected torque and conditional port work."""

import argparse
import hashlib
import json
import math
import os
import subprocess
import tempfile
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
PDF_SHA = "8c6b837c727dfae9ad005ba7f00b4d56cf3e84de5b38713d5d15921b99de76c6"
CORE_SHA = "093bd7a0374a262343661903f5908a4833d64a8906ba0d7c24ae35df684cbcae"
N, J, B, FP, FN = 50.0, 8e-6, 6.4e-4, 0.008, -0.007
AMPLITUDE = math.radians(12)
# Fixed source p229/PDFp16 220dpi reviewed bands; x, positive ink rows,
# negative ink rows, central/outer. The sign of ink is not a direction label.
MARKS = (
    (632, (405, 547), (650, 815), "outer"),
    (670, (390, 490), (630, 833), "outer"),
    (706, (410, 503), (622, 832), "outer"),
    (742, (420, 611), (660, 846), "outer"),
    (800, (427, 547), (701, 835), "central"),
    (836, (375, 477), (711, 808), "central"),
    (872, (335, 481), (700, 798), "central"),
    (908, (380, 466), (694, 796), "central"),
    (982, (396, 455), (760, 813), "central"),
    (1018, (404, 488), (751, 814), "central"),
    (1054, (405, 544), (745, 824), "central"),
    (1090, (389, 579), (729, 817), "central"),
    (1158, (456, 535), (623, 816), "outer"),
    (1194, (401, 605), (684, 816), "outer"),
    (1230, (389, 491), (643, 816), "outer"),
    (1266, (378, 559), (628, 816), "outer"),
)


def guard(pdf):
    p = Path(pdf)
    if p.resolve() != p.absolute() or not p.is_file() or p.stat().st_size != 2287736:
        raise ValueError("wrong Kircanski PDF")
    if hashlib.sha256(p.read_bytes()).hexdigest() != PDF_SHA:
        raise ValueError("wrong Kircanski PDF")
    core = ROOT / "src/oeal/multiphysics.py"
    if core.resolve() != core or hashlib.sha256(core.read_bytes()).hexdigest() != CORE_SHA:
        raise ValueError("reviewed core differs")


def source(pdf):
    guard(pdf)
    from PIL import Image

    with tempfile.TemporaryDirectory() as td:
        prefix = str(Path(td) / "source")
        subprocess.run(
            ["pdftoppm", "-f", "16", "-l", "16", "-r", "220", "-png", str(pdf), prefix],
            check=True,
            capture_output=True,
        )
        im = np.asarray(Image.open(prefix + "-16.png").convert("L"))
    if im.shape != (2365, 1760):
        raise ValueError("source raster calibration geometry differs")
    out = []

    def angle(x):
        return -15 + 30 * (x - 419) / 1064

    for x, pos, neg, region in MARKS:
        # Slight scanned-plot skew: y top .8 goes 225->222 and bottom
        # -.8 1000->998. These are graphical coordinates only.
        top = 225 - 3 * (x - 419) / 1064
        bottom = 1000 - 2 * (x - 419) / 1064
        for sign, (lo, hi) in ((1, pos), (-1, neg)):
            # Pre-reviewed bands avoid isolated grid lines outside traces;
            # at least 3 dark pixels in 7 columns. Dotted grid/ink may overlap.
            ys = np.flatnonzero((im[lo : hi + 1, x - 3 : x + 4] < 100).sum(axis=1) >= 3) + lo
            if not len(ys) or min(ys) <= lo or max(ys) >= hi:
                raise ValueError("source signed ink band absent/censored")

            def value(y, top=top, bottom=bottom):
                return 0.8 - 1.6 * (y - top) / (bottom - top)

            low, high = value(int(max(ys)) + 3), value(int(min(ys)) - 3)
            f = FP if sign > 0 else FN
            models = dict(reflected=N * f, unreflected=f, wrong_N_squared=N * N * f)
            out.append(
                dict(
                    region=region,
                    angle_center_deg=angle(x),
                    angle_box_deg=[angle(x - 3), angle(x + 3)],
                    ink_sign=sign,
                    visible_union_Nm=[low, high],
                    predictions_Nm=models,
                    inside_union={k: low <= v <= high for k, v in models.items()},
                )
            )
    return out


def dynamic_residual(theta, sign, freq):
    """Conditional prescribed angle; NOT recovered author motion."""
    w = math.tau * freq
    v = sign * w * math.sqrt(max(0.0, AMPLITUDE**2 - theta**2))
    acc = -w * w * theta
    friction = FP if sign > 0 else FN
    return N * (J * acc + B * v + friction)


def native_work(freq, steps_per_half):
    from oeal.multiphysics import rk4

    w = math.tau * freq
    dt = 0.5 / freq / steps_per_half
    # angle, Coulomb work, viscous work, inertial work,
    # equivalent reflected work, incorrect reflected torque*rotor angle work.
    x = np.array([-AMPLITUDE, 0.0, 0.0, 0.0, 0.0, 0.0])
    for half, fric in enumerate((FP, FN)):
        # Split exact turning points; directional branch fixed per half.
        def rhs(t, _x, fric=fric):
            v = AMPLITUDE * w * math.sin(w * t)
            a = AMPLITUDE * w * w * math.cos(w * t)
            torque = J * a + B * v + fric
            return np.array([v, fric * v, B * v * v, J * a * v, N * torque * v / N, N * torque * v])

        for j in range(steps_per_half):
            x = rk4(rhs, (half * steps_per_half + j) * dt, x, dt)
    independent_coulomb = 2 * AMPLITUDE * (FP - FN)
    independent_viscous = math.pi * B * AMPLITUDE**2 * w
    total = independent_coulomb + independent_viscous
    ref = np.array([-AMPLITUDE, independent_coulomb, independent_viscous, 0.0, total, N * total])
    return dict(
        frequency_Hz=freq,
        native_steps=2 * steps_per_half,
        dt_s=dt,
        rotor_angle_end_rad=float(x[0]),
        coulomb_work_J=float(x[1]),
        viscous_work_J=float(x[2]),
        inertia_net_work_J=float(x[3]),
        equivalent_reflected_work_J=float(x[4]),
        wrong_reflected_torque_rotor_angle_work_J=float(x[5]),
        analytic_work_J=total,
        angle_absolute_error_rad=float(abs(x[0] - ref[0])),
        max_work_absolute_error_J=float(np.max(abs(x[1:] - ref[1:]))),
        actual_fixed_output_work_J=0.0,
    )


def report(pdf):
    rows = source(pdf)
    for row in rows:
        theta = math.radians(row["angle_center_deg"])
        # Sign bins of source ink are not direction labels. The sign used
        # for candidate conditioning only follows the source Coulomb law.
        row["conditional_dynamic"] = []
        for freq in (0.1, 0.5, 1.0):
            value = dynamic_residual(theta, row["ink_sign"], freq)
            lo, hi = row["visible_union_Nm"]
            row["conditional_dynamic"].append(
                dict(frequency_Hz=freq, predicted_Nm=value, inside_union=lo <= value <= hi)
            )
    runs = []
    for freq in (0.1, 0.5, 1.0):
        runs.append(
            dict(
                frequency_Hz=freq,
                coarse=native_work(freq, 400),
                fine=native_work(freq, 800),
                peak_viscous_reflected_Nm=N * B * AMPLITUDE * math.tau * freq,
                peak_inertia_reflected_Nm=N * J * AMPLITUDE * (math.tau * freq) ** 2,
            )
        )
    return dict(
        source_sha256=PDF_SHA,
        classic_id="7.4",
        source_fig13_axis="rotor angle deg",
        source_prose_x_axis="torque-sensor output",
        source_axis_conflict=True,
        source_frequency_Hz=None,
        source_synchronized_velocity=False,
        source_motor_friction_Nm=[FP, FN],
        source_motor_inertia_kg_m2=J,
        source_motor_viscous_Nms=B,
        source_gear_ratio=N,
        assumed_amplitude_deg=12,
        source_graph=rows,
        native_prescribed_work=runs,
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

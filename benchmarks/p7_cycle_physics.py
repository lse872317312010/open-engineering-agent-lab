"""Cross-check current-created torque using flux linkage and periodic magnetic coenergy."""

import argparse
import csv
import json
import math
from pathlib import Path

import numpy as np
from scipy.interpolate import CubicSpline

from oeal.transforms import clarke, park


def check(path, output):
    raw = json.loads(path.read_text())
    pts = [r for r in raw["points"] if r["group"] == "table"]
    axis = np.deg2rad(np.arange(181) * 0.5)
    if [(p["angle_deg"], p["iq_a"]) for p in pts] != [
        (i * 0.5, q) for i in range(181) for q in (-1, 0, 1)
    ]:
        raise ValueError("incomplete raw grid")
    p = raw["pole_pairs"]
    offset = raw["electrical_zero_rad"]
    fe = np.array(
        [
            (
                *park(*clarke(*r["flux_abc_wb"])[:2], offset + p * math.radians(r["angle_deg"])),
                r["torque_nm"],
            )
            for r in pts
        ]
    ).reshape(181, 3, 3)
    checks = []
    rows = []
    for k, q in enumerate((-1, 0, 1)):
        fd, fq, torque = fe[:, k].T
        # Integral from zero to the operating current, trapezoidal on this current segment.
        increment = 1.5 * q * (fq + fe[:, 1, 1]) / 2
        increment[0] = increment[-1] = (increment[0] + increment[-1]) / 2
        derivative = CubicSpline(axis, increment, bc_type="periodic")(axis, 1)
        estimate = derivative + 1.5 * p * q * fd
        delta = estimate - (torque - fe[:, 1, 2])
        for angle, t, t0, expected in zip(
            np.rad2deg(axis), torque, fe[:, 1, 2], estimate, strict=True
        ):
            rows.append(
                dict(
                    angle_deg=angle,
                    iq_a=q,
                    native_total_mnm=1000 * t,
                    incremental_native_mnm=1000 * (t - t0),
                    incremental_coenergy_mnm=1000 * expected,
                )
            )
        checks.append(
            dict(
                iq_a=q,
                min_mnm=1000 * torque.min(),
                max_mnm=1000 * torque.max(),
                mean_native_mnm=1000 * np.trapezoid(torque, axis) / (axis[-1] - axis[0]),
                mean_flux_mnm=1000 * 1.5 * p * q * np.trapezoid(fd, axis) / (axis[-1] - axis[0]),
                max_increment_delta_mnm=1000 * max(abs(delta)),
            )
        )
    output.mkdir(parents=True, exist_ok=True)
    with (output / "coenergy.csv").open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    (output / "coenergy.json").write_text(json.dumps(checks, indent=2, allow_nan=False) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("captures", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    check(args.captures, args.output)

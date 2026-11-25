"""Build and interpolate a bounded SPMSM_001 field table in true mechanical coordinates."""

import argparse
import hashlib
import json
import math
import time
from concurrent.futures import ThreadPoolExecutor
from itertools import product
from pathlib import Path

import numpy as np
from p7_live_slotted import MODELS, POLE_PAIRS, SlottedXFEMM
from p7_live_xfemm import FieldSample
from scipy.interpolate import RegularGridInterpolator

from oeal.transforms import clarke, inverse_clarke, inverse_park, park

ANGLES_DEG = (0.0, 0.2, 0.4, 0.6, 0.8, 1.0)
ID_A = (-0.6, 0.0, 0.6)
IQ_A = (-1.5, 0.0, 0.8)
GRID = "grid0-open"


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def build(bundle, xfemm, output, jobs):
    from p7_slotted_reversal_report import logged_sample, sample_record

    started = time.monotonic()
    output.mkdir(parents=True)
    coords = list(product(ANGLES_DEG, ID_A, IQ_A))

    def capture(index, offset):
        angle, d, q = coords[index]
        folder = output / f"point-{index:02}"
        frame = offset + POLE_PAIRS * math.radians(angle)
        phases = inverse_clarke(*inverse_park(d, q, frame))
        field = SlottedXFEMM(xfemm, folder, bundle, GRID)
        sample = field.solve(phases, math.radians(angle))
        if sample_record(sample) != sample_record(logged_sample(folder)):
            raise ValueError("field sample and native log disagree")
        result = dict(
            sample_record(sample),
            angle_deg=angle,
            id_a=d,
            iq_a=q,
            log_sha256=sha(folder / "last-solver.log"),
            query_sha256=sha(folder / "query.lua"),
        )
        return result

    origin = coords.index((0.0, 0.0, 0.0))
    open_point = capture(origin, 0.0)
    alpha, beta, _ = clarke(*open_point["flux_abc_wb"])
    offset = math.atan2(beta, alpha)
    with ThreadPoolExecutor(max_workers=jobs) as workers:
        pending = {i: workers.submit(capture, i, offset) for i in range(len(coords)) if i != origin}
        points = [open_point if i == origin else pending[i].result() for i in range(len(coords))]
    result = {
        "schema": "oeal.local-field.v1",
        "grid": GRID,
        "model_sha256": MODELS[GRID],
        "xfemm_sha256": sha(xfemm),
        "electrical_zero_rad": offset,
        "points": points,
        "wall_time_s": time.monotonic() - started,
        "jobs": jobs,
    }
    (output / "table.json").write_text(json.dumps(result, allow_nan=False, indent=2) + "\n")


class LocalFieldTable:
    def __init__(self, path, calibrated_zero):
        raw = json.loads(path.read_text())
        self.zero = raw["electrical_zero_rad"]
        if (
            raw["schema"] != "oeal.local-field.v1"
            or raw["grid"] != GRID
            or raw["model_sha256"] != MODELS[GRID]
            or not math.isclose(self.zero, calibrated_zero, rel_tol=0.0, abs_tol=1e-6)
        ):
            raise ValueError(
                "field table differs from the native model or calibrated electrical zero"
            )
        self.solver_sha256 = raw["xfemm_sha256"]
        axes = (ANGLES_DEG, ID_A, IQ_A)
        values = []
        for point, location in zip(raw["points"], product(*axes), strict=True):
            angle, d, q = location
            if tuple(point[k] for k in ("angle_deg", "id_a", "iq_a")) != location:
                raise ValueError("field table coordinates do not form the declared grid")
            frame = self.zero + POLE_PAIRS * math.radians(angle)
            expected = inverse_clarke(*inverse_park(d, q, frame))
            if not np.allclose(point["current_abc_a"], expected, rtol=0.0, atol=1e-12):
                raise ValueError("field table excitation differs from the dq coordinates")
            alpha, beta, zero = clarke(*point["flux_abc_wb"])
            values.append(
                (
                    *park(alpha, beta, frame),
                    zero,
                    point["torque_nm"],
                    point["gap_r_t"],
                    point["gap_t_t"],
                )
            )
        if not np.isfinite(values).all():
            raise ValueError("nonfinite field table")
        shape = tuple(map(len, axes)) + (6,)
        self.interpolator = RegularGridInterpolator(axes, np.asarray(values).reshape(shape))
        self.lower = np.array([axis[0] for axis in axes])
        self.upper = np.array([axis[-1] for axis in axes])
        self.calls = 0

    def sample(self, current_ab, theta):
        frame = self.zero + POLE_PAIRS * theta
        d, q = park(*current_ab, frame)
        location = (math.degrees(theta), d, q)
        if (
            not np.isfinite(location).all()
            or np.any(location < self.lower - 1e-12)
            or np.any(location > self.upper + 1e-12)
        ):
            raise ValueError(f"field query outside (angle_deg, id_a, iq_a) grid: {location}")
        point = np.clip(location, self.lower, self.upper)
        fd, fq, f0, torque, br, bt = self.interpolator(point[None, :])[0]
        self.calls += 1
        flux = inverse_clarke(*inverse_park(fd, fq, frame), f0)
        return FieldSample(
            np.asarray(inverse_clarke(*current_ab)),
            np.asarray(flux),
            float(torque),
            np.asarray([br, bt]),
            0,
            0,
        )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("bundle", "xfemm", "output"):
        parser.add_argument(f"--{key}", type=Path, required=True)
    parser.add_argument("--jobs", type=int, default=1)
    args = parser.parse_args()
    build(args.bundle, args.xfemm, args.output, args.jobs)

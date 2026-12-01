"""Build a periodic switched-circuit field table and query it in stationary coordinates."""

import argparse
import json
import math
import time
from concurrent.futures import ThreadPoolExecutor
from itertools import product
from pathlib import Path

import numpy as np
from p7_live_slotted import MODELS, POLE_PAIRS, SlottedXFEMM
from p7_live_xfemm import FieldSample
from p7_local_field_table import GRID, sha
from scipy.interpolate import CubicSpline

from oeal.transforms import clarke, inverse_clarke, inverse_park, park

D = (-0.6, 0.0, 0.6)
Q = (-1.5, 0.0, 1.5)


def build(source, bundle, xfemm, output, jobs):
    from p7_slotted_reversal_report import check_field_angle, logged_sample, sample_record

    started = time.monotonic()
    raw = json.loads((source / "captures.json").read_text())
    if raw["model_sha256"] != MODELS or sha(xfemm) != raw["xfemm_sha256"]:
        raise ValueError("use the same calibrated native model and binary")
    zero = raw["electrical_zero_rad"]
    origins = {
        p["angle_deg"]: p for p in raw["points"] if p["group"] == "table" and p["iq_a"] == 0.0
    }
    coords = list(product(range(91), D, Q))
    output.mkdir(parents=True)

    def point(index):
        angle, d, q = coords[index]
        theta = math.radians(angle)
        frame = zero + POLE_PAIRS * theta
        if d == q == 0.0:
            p = origins[angle]
            folder = source / p["folder"]
            if sha(folder / "last-solver.log") != p["log_sha256"]:
                raise ValueError("inconsistent reused open-circuit point")
            sample = logged_sample(folder)
            key = "capture/" + folder.name
        else:
            folder = output / f"point-{index:04}"
            field = SlottedXFEMM(xfemm, folder, bundle, GRID)
            sample = field.solve(inverse_clarke(*inverse_park(d, q, frame)), theta)
            if sample_record(sample) != sample_record(logged_sample(folder)):
                raise ValueError("native sample and archived field log disagree")
            key = "plant/" + folder.name
        check_field_angle(folder, theta)
        alpha, beta, f0 = clarke(*sample.flux_abc_wb)
        vals = [*park(alpha, beta, frame), f0, sample.torque_nm, *sample.gap_b_t]
        return dict(
            angle_deg=angle,
            id_a=d,
            iq_a=q,
            values=vals,
            folder=key,
            log_sha256=sha(folder / "last-solver.log"),
            query_sha256=sha(folder / "query.lua"),
        )

    with ThreadPoolExecutor(max_workers=jobs) as pool:
        points = list(pool.map(point, range(len(coords))))
    record = dict(
        schema="oeal.cycle-plant.v1",
        model_sha256=MODELS[GRID],
        electrical_zero_rad=zero,
        xfemm_sha256=raw["xfemm_sha256"],
        points=points,
        wall_time_s=time.monotonic() - started,
    )
    path = output / "plant.json"
    path.write_text(json.dumps(record, allow_nan=False, separators=(",", ":")) + "\n")
    CyclePlant(path, zero)


class CyclePlant:
    def __init__(self, path, calibrated_zero):
        raw = json.loads(path.read_text())
        self.zero = raw["electrical_zero_rad"]
        if (
            raw["schema"] != "oeal.cycle-plant.v1"
            or raw["model_sha256"] != MODELS[GRID]
            or abs(self.zero - calibrated_zero) > 1e-6
        ):
            raise ValueError("periodic plant calibration mismatch")
        pts = raw["points"]
        if [(p["angle_deg"], p["id_a"], p["iq_a"]) for p in pts] != list(product(range(91), D, Q)):
            raise ValueError("incomplete periodic plant grid")
        vals = np.asarray([p["values"] for p in pts], dtype=float).reshape(91, 3, 3, 6)
        seam = abs(vals[0] - vals[-1])
        if (
            not np.isfinite(vals).all()
            or seam[:, :, :3].max() > 0.00015
            or seam[:, :, 3].max() > 0.008
        ):
            raise ValueError("independent seam fields differ beyond the flux/torque budget")
        vals[0] = vals[-1] = 0.5 * (vals[0] + vals[-1])
        self.coeff = CubicSpline(np.arange(91), vals, axis=0, bc_type="periodic").c
        self.calls = 0
        self.solver_sha256 = raw["xfemm_sha256"]

    def sample(self, current_ab, theta):
        frame = self.zero + POLE_PAIRS * theta
        d, q = park(*current_ab, frame)
        if not (-0.600000000001 <= d <= 0.600000000001 and -1.500000000001 <= q <= 1.500000000001):
            raise ValueError(f"periodic plant current outside characterized range: id={d}, iq={q}")
        x = math.degrees(theta) % 90
        i = min(89, int(x))
        x -= i
        di = int(d >= 0)
        qi = int(q >= 0)
        fd = min(1.0, max(0.0, (d - D[di]) / 0.6))
        fq = min(1.0, max(0.0, (q - Q[qi]) / 1.5))
        a, b, c, e = self.coeff[:, i, di : di + 2, qi : qi + 2]
        v = ((a * x + b) * x + c) * x + e
        low = v[0, 0] + fq * (v[0, 1] - v[0, 0])
        high = v[1, 0] + fq * (v[1, 1] - v[1, 0])
        ld, lq, f0, t, br, bt = low + fd * (high - low)
        self.calls += 1
        flux = inverse_clarke(*inverse_park(ld, lq, frame), f0)
        return FieldSample(
            np.asarray(inverse_clarke(*current_ab)),
            np.asarray(flux),
            float(t),
            np.asarray([br, bt]),
            0,
            0,
        )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("source", "bundle", "xfemm", "output"):
        parser.add_argument("--" + key, required=True, type=Path)
    parser.add_argument("--jobs", type=int, default=3)
    args = parser.parse_args()
    build(args.source, args.bundle, args.xfemm, args.output, args.jobs)

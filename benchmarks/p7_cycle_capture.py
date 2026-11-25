"""Capture independent native SPMSM field samples over one mechanical pole-pair pitch."""

import argparse
import json
import math
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
from p7_live_slotted import MODELS, POLE_PAIRS, SlottedXFEMM, cross_check
from p7_local_field_table import sha
from p7_slotted_reversal_report import check_field_angle, logged_sample, sample_record

from oeal.transforms import clarke, inverse_clarke, inverse_park


def capture(bundle, xfemm, output, jobs):
    started = time.monotonic()
    output.mkdir(parents=True)
    origin = SlottedXFEMM(xfemm, output / "origin", bundle, "grid0-open")
    base = origin.solve([0.0, 0.0, 0.0], 0.0)
    reference = cross_check(bundle, base)
    alpha, beta, _ = clarke(*base.flux_abc_wb)
    zero = math.atan2(beta, alpha)
    coords = [("table", i * 0.5, q, "grid0-open") for i in range(181) for q in (-1.0, 0.0, 1.0)]
    for i in range(18):
        angle = 0.25 + 5 * i
        q = (-0.73, 0.41, -0.36, 0.79)[i % 4]
        for delta, group in ((0.0, "check"), (-0.05, "left"), (0.05, "right")):
            coords.append((group, angle + delta, q, "grid0-open"))
        if i % 3 == 0:
            coords.append(("refined", angle, q, "grid1-open"))

    def point(pair):
        idx, (group, angle, q, grid) = pair
        folder = output / f"point-{idx:04}"
        theta = math.radians(angle)
        phases = inverse_clarke(*inverse_park(0.0, q, zero + POLE_PAIRS * theta))
        field = SlottedXFEMM(xfemm, folder, bundle, grid)
        sample = field.solve(phases, theta)
        raw = logged_sample(folder)
        check_field_angle(folder, theta)
        if sample_record(sample) != sample_record(raw) or not np.allclose(
            phases, raw.current_abc_a, atol=1e-12, rtol=0
        ):
            raise ValueError(f"inconsistent native point {idx}")
        return dict(
            sample_record(raw),
            angle_deg=angle,
            iq_a=q,
            grid=grid,
            group=group,
            folder=folder.name,
            query_sha256=sha(folder / "query.lua"),
            log_sha256=sha(folder / "last-solver.log"),
        )

    with ThreadPoolExecutor(max_workers=jobs) as pool:
        points = list(pool.map(point, enumerate(coords)))
    data = dict(
        schema="oeal.cycle-captures.v1",
        pole_pairs=POLE_PAIRS,
        electrical_zero_rad=zero,
        resistance_ohm=0.34716,
        xfemm_sha256=sha(xfemm),
        model_sha256=MODELS,
        reference=reference,
        points=points,
        jobs=jobs,
        runtime_s=time.monotonic() - started,
    )
    (output / "captures.json").write_text(json.dumps(data, allow_nan=False) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("bundle", "xfemm", "output"):
        parser.add_argument("--" + key, type=Path, required=True)
    parser.add_argument("--jobs", type=int, default=3)
    args = parser.parse_args()
    capture(args.bundle, args.xfemm, args.output, args.jobs)

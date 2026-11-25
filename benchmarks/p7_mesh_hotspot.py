"""Localize mesh-sensitive torque and check a fine-grid correction at held-out angles."""

import argparse
import json
import math
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from p7_live_slotted import NATIVE_GRIDS, SlottedXFEMM
from p7_local_field_table import sha
from p7_slotted_reversal_report import check_field_angle, logged_sample, sample_record

from oeal.transforms import inverse_clarke, inverse_park


def survey(bundle, xfemm, envelope, output, jobs):
    env = json.loads(envelope.read_text())
    zero = env["electrical_zero_rad"]
    output.mkdir(parents=True)
    recorded = {}

    def solve(task):
        a, grid = task
        theta = math.radians(a)
        curr = inverse_clarke(*inverse_park(0.0, -1.0, zero + 4 * theta))
        folder = output / grid / f"a{a:.4f}"
        model = SlottedXFEMM(xfemm, folder, bundle, grid)
        point = model.solve(curr, theta)
        check_field_angle(folder, theta)
        if sample_record(point) != sample_record(logged_sample(folder)):
            raise ValueError("native field and raw log disagree")
        return (a, grid), dict(
            angle_deg=a,
            grid=grid,
            torque_mnm=1000 * point.torque_nm,
            flux_abc_wb=point.flux_abc_wb.tolist(),
            nodes=point.nodes,
            query_sha256=sha(folder / "query.lua"),
            log_sha256=sha(folder / "last-solver.log"),
        )

    def capture(pool, angles, grids):
        pending = [(a, g) for a in angles for g in grids if (a, g) not in recorded]
        recorded.update(pool.map(solve, pending))

    def torque(a, g):
        return recorded[a, g]["torque_mnm"]

    low, fine, last = "grid0-open", "grid1-open", "grid2-open"
    axis = [i * 2.5 for i in range(36)]
    with ThreadPoolExecutor(max_workers=jobs) as pool:
        capture(pool, axis, (low, fine))

        def delta(a):
            return abs(torque(a, low) - torque(a, fine))

        peaks = [max(axis[i : i + 6], key=delta) for i in range(0, 36, 6)]
        center = max(peaks, key=delta)
        local = [round((center + d) % 90, 4) for d in (-1.25, -0.625, 0.0, 0.625, 1.25)]
        capture(pool, local, (low, fine))
        capture(pool, sorted(set(peaks + local)), (last,))

    def diff(a):
        return torque(a, fine) - torque(a, low)

    checks = []
    for i in (1, 3):
        a = local[i]
        corrected = torque(a, low) + 0.5 * (diff(local[i - 1]) + diff(local[i + 1]))
        checks.append(
            dict(
                angle_deg=a,
                raw_mnm=torque(a, low),
                corrected_mnm=corrected,
                fine_mnm=torque(a, fine),
                finest_mnm=torque(a, last),
            )
        )
    result = dict(
        schema="oeal.mesh-hotspot.v1",
        iq_a=-1.0,
        id_a=0.0,
        axis=axis,
        peaks=peaks,
        center=center,
        local=local,
        checks=checks,
        points=list(recorded.values()),
        model_sha256=NATIVE_GRIDS,
        xfemm_sha256=sha(xfemm),
        envelope_sha256=sha(envelope),
    )
    (output / "survey.json").write_text(json.dumps(result, allow_nan=False, indent=2) + "\n")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for k in ("bundle", "xfemm", "envelope", "output"):
        p.add_argument("--" + k, required=True, type=Path)
    p.add_argument("--jobs", type=int, default=3)
    a = p.parse_args()
    survey(a.bundle, a.xfemm, a.envelope, a.output, a.jobs)

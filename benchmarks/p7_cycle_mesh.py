"""Resolve the final PWM period on three original SPMSM grids at identical states."""

import argparse
import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
from p7_live_slotted import NATIVE_GRIDS, SlottedXFEMM
from p7_local_field_table import sha
from p7_slotted_reversal_report import check_field_angle, logged_sample, sample_record


def audit(run, bundle, xfemm, output, jobs):
    data = np.genfromtxt(run / "switching.csv", delimiter=",", names=True)
    last = np.flatnonzero(data["tick"] == data["tick"][-1])
    ids = [int(last[0] - 1), *[int(i) for i in last]]
    output.mkdir(parents=True)

    def solve(where):
        grid, i = where
        row = data[i]
        root = output / grid / f"end-{i}"
        f = SlottedXFEMM(xfemm, root, bundle, grid)
        point = f.solve([row[f"i_{p}_a"] for p in "abc"], row["theta_rad"])
        if sample_record(point) != sample_record(logged_sample(root)):
            raise ValueError("native field/log mismatch")
        check_field_angle(root, row["theta_rad"])
        return dict(
            index=i,
            grid=grid,
            torque_mnm=point.torque_nm * 1000,
            flux_abc_wb=point.flux_abc_wb.tolist(),
            nodes=point.nodes,
            elements=point.elements,
            log_sha256=sha(root / "last-solver.log"),
            query_sha256=sha(root / "query.lua"),
        )

    with ThreadPoolExecutor(max_workers=jobs) as pool:
        pts = list(pool.map(solve, [(g, i) for g in NATIVE_GRIDS for i in ids]))
    means = {}
    for grid in NATIVE_GRIDS:
        values = [p["torque_mnm"] for p in pts if p["grid"] == grid]
        means[grid] = float(
            np.average((np.array(values[1:]) + values[:-1]) / 2, weights=data["dwell_s"][last])
        )
    rec = dict(
        points=pts,
        means_mnm=means,
        end_ms=1000 * float(data["end_s"][-1]),
        grid_sha256=NATIVE_GRIDS,
        trace_sha256=sha(run / "switching.csv"),
        xfemm_sha256=sha(xfemm),
    )
    (output / "mesh.json").write_text(json.dumps(rec, allow_nan=False, indent=2) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for k in ("run", "bundle", "xfemm", "output"):
        parser.add_argument("--" + k, type=Path, required=True)
    parser.add_argument("--jobs", type=int, default=2)
    args = parser.parse_args()
    audit(args.run, args.bundle, args.xfemm, args.output, args.jobs)

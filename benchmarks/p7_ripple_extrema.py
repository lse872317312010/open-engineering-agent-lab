"""Check the table-selected maxima and minima of the final three braking sectors with native FEM."""

import argparse
import json
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
from p7_cogging_windows import review
from p7_live_slotted import NATIVE_GRIDS, SlottedXFEMM
from p7_local_field_table import sha
from p7_ripple_review import without_amplitude


def extrema(dwell, window):
    angles = np.rad2deg(dwell["theta_rad"])
    lo, hi = window["start_deg"], window["end_deg"]
    interior = np.flatnonzero((angles > lo) & (angles < hi))
    a = np.r_[lo, angles[interior], hi]

    def samples(key):
        data = np.asarray(dwell[key])
        return np.r_[np.interp(lo, angles, data), data[interior], np.interp(hi, angles, data)]

    torque = 1000 * samples("torque_nm")
    if not np.isclose(torque.max() - torque.min(), window["peak_to_peak_mnm"], atol=1e-8, rtol=0):
        raise ValueError("extrema disagree with the full-dwell window report")
    currents = np.column_stack([samples(f"i_{p}_a") for p in "abc"])
    return [
        dict(
            end_deg=hi,
            kind=kind,
            angle_deg=float(a[i]),
            abc_a=currents[i].tolist(),
            table_mnm=float(torque[i]),
        )
        for kind, i in (("min", torque.argmin()), ("max", torque.argmax()))
    ]


def solve(job):
    point, model, solver, folder = job
    field = SlottedXFEMM(solver, folder, model, "grid1-open")
    sample = field.solve(point["abc_a"], np.deg2rad(point["angle_deg"]))
    if not np.allclose(sample.current_abc_a, point["abc_a"], atol=1e-10, rtol=0):
        raise ValueError("native field read back different phase currents")
    return point | {"refined_mnm": 1000 * sample.torque_nm}


def run(path, model, solver, output, workers, also_match=None):
    info = review(path)
    if len(info["windows"]) < 3:
        raise ValueError("need three complete sectors")
    dwell = json.loads(path.read_text())["signals"]["dwell"]
    edges = {w["end_deg"] for w in info["windows"][-3:]}
    if also_match:
        other = review(also_match)
        if without_amplitude(other["request"]) != without_amplitude(info["request"]):
            raise ValueError("matched comparison requires the same operating point")
        if len(other["windows"]) < 3:
            raise ValueError("comparison needs three complete sectors")
        edges.update(w["end_deg"] for w in other["windows"][-3:])
    windows = [w for w in info["windows"] if w["end_deg"] in edges]
    if len(windows) != len(edges):
        raise ValueError("missing requested angular sector on source trajectory")
    points = [p for w in windows for p in extrema(dwell, w)]
    jobs = [(p, model, solver, output / f"{p['end_deg']:g}-{p['kind']}") for p in points]
    with ProcessPoolExecutor(max_workers=workers) as pool:
        records = list(pool.map(solve, jobs))
    data = dict(
        result_sha256=info["result_sha256"],
        model_sha256=NATIVE_GRIDS["grid1-open"],
        solver_sha256=sha(solver),
        grid="grid1-open",
        points=records,
    )
    (output / "extrema.json").write_text(json.dumps(data, indent=2, allow_nan=False) + "\n")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for key in ("result", "model", "solver", "output"):
        p.add_argument(key, type=Path)
    p.add_argument("--workers", type=int, default=1)
    p.add_argument("--also-match", type=Path, help="also solve the last three sectors of this run")
    args = p.parse_args()
    run(args.result, args.model, args.solver, args.output, args.workers, args.also_match)

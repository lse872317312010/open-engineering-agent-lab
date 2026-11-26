"""Replay field torque on the last three braking sectors at fixed trajectory states."""

import argparse
import json
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
from p7_cogging_windows import review
from p7_live_slotted import NATIVE_GRIDS, SlottedXFEMM
from p7_local_field_table import sha


def solve(job):
    model, solver, directory, theta, t, abc, table = job
    field = SlottedXFEMM(solver, directory / f"{theta:.1f}", model, "grid1-open")
    sample = field.solve(abc, np.deg2rad(theta))
    if not np.allclose(sample.current_abc_a, abc, rtol=0, atol=1e-10):
        raise ValueError("field current readback disagrees with trajectory")
    return dict(
        angle_deg=theta, time_s=t, abc_a=abc, table_mnm=table, refined_mnm=1000 * sample.torque_nm
    )


def analyze(records, windows):
    results = []
    for w in windows:
        nodes = [r for r in records if w["start_deg"] <= r["angle_deg"] <= w["end_deg"]]
        if len(nodes) != 31 or not np.allclose(np.diff([r["angle_deg"] for r in nodes]), 0.5):
            raise ValueError("need all 31 half-degree nodes per sector")
        t = np.asarray([r["time_s"] for r in nodes])
        if not np.all(np.diff(t) > 0):
            raise ValueError("time must increase across the sampled sector")
        delta = np.array([r["refined_mnm"] - r["table_mnm"] for r in nodes])
        fine = float(np.trapezoid(delta, t) / (t[-1] - t[0]))
        coarse = float(np.trapezoid(delta[::2], t[::2]) / (t[-1] - t[0]))
        results.append(
            dict(
                end_deg=w["end_deg"],
                full_table_mnm=w["mean_mnm"],
                correction_mnm=fine,
                correction_1deg_mnm=coarse,
                estimated_refined_mnm=w["mean_mnm"] + fine,
            )
        )
    return results


def run(path, model, solver, output, workers):
    study = review(path)
    windows = study["windows"][-3:]
    if len(windows) != 3:
        raise ValueError("need at least three complete braking sectors")
    result = json.loads(path.read_text())
    dwell = result["signals"]["dwell"]
    angle = np.rad2deg(dwell["theta_rad"])
    lo, hi = windows[0]["start_deg"], windows[-1]["end_deg"]
    if not np.all(np.diff(angle) >= 0):
        raise ValueError("trajectory requires forward motion")
    jobs = []
    for theta in np.arange(lo, hi + 0.25, 0.5).tolist():
        t, torque, *abc = [
            float(np.interp(theta, angle, dwell[k]))
            for k in ("end_s", "torque_nm", "i_a_a", "i_b_a", "i_c_a")
        ]
        jobs.append((model, solver, output, theta, t, abc, 1000 * torque))
    with ProcessPoolExecutor(max_workers=workers) as pool:
        records = list(pool.map(solve, jobs))
    payload = dict(
        grid="grid1-open",
        model_sha256=NATIVE_GRIDS["grid1-open"],
        solver_sha256=sha(solver),
        result_sha256=study["result_sha256"],
        windows=analyze(records, windows),
        points=records,
    )
    (output / "review.json").write_text(json.dumps(payload, indent=2, allow_nan=False) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("result", "model", "solver", "output"):
        parser.add_argument(key, type=Path)
    parser.add_argument("--workers", type=int, default=1)
    args = parser.parse_args()
    run(args.result, args.model, args.solver, args.output, args.workers)

"""Audit complete PWM periods at mechanical travel milestones using direct native fields."""

import argparse
import csv
import json
import math
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
from check_p7_live_field_loop import check_run
from p7_live_slotted import SlottedXFEMM
from p7_local_field_table import GRID, sha
from p7_slotted_reversal_report import check_field_angle, logged_sample, sample_record


def verify(run, bundle, xfemm, output, jobs):
    case, summary, _, field = check_run(run, require_acceptance=False)
    if summary.get("transient_field") != "cycle-field-table":
        raise ValueError("expected a periodic field-table run")
    result = json.loads((run.parent / "result.json").read_text())
    if result["config"] != case or result["table_sha256"] != summary["table_sha256"]:
        raise ValueError("wrong run result or field table")
    origin = math.degrees(case["initial_theta_mechanical_rad"])
    travel = np.rad2deg(field["theta_rad"]) - origin
    ticks = {min(15, case["control_ticks"] - 1), case["control_ticks"] - 1}
    for angle in (30, 60, 90):
        passes = np.flatnonzero(travel >= angle)
        if len(passes):
            ticks.add(int(field["tick"][passes[0]]))
    groups = {t: np.flatnonzero(field["tick"] == t) for t in sorted(ticks)}
    indices = sorted({int(i) for ids in groups.values() for i in [ids[0] - 1, *ids]})
    if indices[0] < 0:
        raise ValueError("audit complete cycles following the startup period")
    output.mkdir(parents=True)

    def capture(i):
        row = field[i]
        theta = row["theta_rad"]
        phases = [row[f"i_{p}_a"] for p in "abc"]
        folder = output / f"end-{i}"
        solver = SlottedXFEMM(xfemm, folder, bundle, GRID)
        native = solver.solve(phases, theta)
        if sample_record(native) != sample_record(logged_sample(folder)):
            raise ValueError("field log readback failed")
        check_field_angle(folder, theta)
        flux = [row[f"flux_{p}_wb"] for p in "abc"]
        return dict(
            index=i,
            native_mnm=native.torque_nm * 1000,
            fast_mnm=row["torque_nm"] * 1000,
            flux_mwb=max(abs(native.flux_abc_wb - flux)) * 1000,
            log_sha256=sha(folder / "last-solver.log"),
            query_sha256=sha(folder / "query.lua"),
        )

    with ThreadPoolExecutor(max_workers=jobs) as pool:
        points = {p["index"]: p for p in pool.map(capture, indices)}
    cycles = []
    for t, ids in groups.items():
        mean = np.average(
            [(points[i - 1]["native_mnm"] + points[i]["native_mnm"]) / 2 for i in ids],
            weights=field["dwell_s"][ids],
        )
        stored = result["rows"][t]
        cycles.append(
            dict(
                tick=t,
                end_ms=stored["end_ms"],
                travel_deg=travel[ids[-1]],
                native_mnm=mean,
                fast_mnm=stored["mean_mnm"],
                delta_mnm=abs(stored["mean_mnm"] - mean),
            )
        )
    worst_t = max(c["delta_mnm"] for c in cycles)
    worst_f = max(p["flux_mwb"] for p in points.values())
    meta = dict(
        cycles=cycles,
        n_points=len(points),
        max_torque_delta_mnm=worst_t,
        max_flux_delta_mwb=worst_f,
        passed=bool(worst_t <= 8 and worst_f <= 0.15),
        xfemm_sha256=sha(xfemm),
        trace_sha256=sha(run / "switching.csv"),
        table_sha256=summary["table_sha256"],
    )
    with (output / "points.csv").open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(next(iter(points.values()))))
        writer.writeheader()
        writer.writerows(points.values())
    (output / "audit.json").write_text(json.dumps(meta, allow_nan=False, indent=2) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("run", "bundle", "xfemm", "output"):
        parser.add_argument("--" + key, type=Path, required=True)
    parser.add_argument("--jobs", type=int, default=3)
    args = parser.parse_args()
    verify(args.run, args.bundle, args.xfemm, args.output, args.jobs)

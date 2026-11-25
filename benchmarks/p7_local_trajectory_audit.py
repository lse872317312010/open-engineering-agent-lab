"""Re-solve every dwell boundary on a prescribed fast trajectory and integrate native torques."""

import argparse
import csv
import json
import math
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
from p7_drive_experiment import average_torque_per_tick
from p7_live_field_loop import write_json
from p7_live_slotted import SlottedXFEMM
from p7_local_drive import reduce_run
from p7_local_field_table import GRID, sha
from p7_slotted_reversal_report import check_field_angle, logged_sample, sample_record


def audit(run, bundle, xfemm, output, jobs, replay=False):
    response = reduce_run(run)
    if response["backend"] != "table":
        raise ValueError("supply a switched trajectory generated with the field table")
    solver_digest = sha(xfemm) if xfemm is not None else None
    if not replay and (solver_digest is None or bundle is None):
        raise ValueError("native capture requires a model bundle and XFEMM")
    field = np.genfromtxt(run / "switching.csv", delimiter=",", names=True)
    output.mkdir(parents=True, exist_ok=replay)
    stored = []
    if replay:
        with (output / "endpoints.csv").open(newline="") as stream:
            stored = list(csv.DictReader(stream))
        if len(stored) != len(field):
            raise ValueError("native capture count differs from the switching trace")
        prior = output / "trajectory.json"
        if prior.is_file():
            metadata = json.loads(prior.read_text())
            if (
                metadata["input_sha256"] != sha(run / "input.json")
                or metadata["source_trace_sha256"] != sha(run / "switching.csv")
                or metadata["table_sha256"] != response["table_sha256"]
            ):
                raise ValueError("the replay inputs differ from the original capture")
            solver_digest = metadata["xfemm_sha256"]
        if solver_digest is None:
            raise ValueError("supply the original XFEMM binary to recover an unscored capture")

    def probe(index):
        row = field[index]
        folder = output / f"point-{index:04}"
        angle = float(row["theta_rad"])
        current = [float(row[f"i_{phase}_a"]) for phase in "abc"]
        if replay:
            if sha(folder / "last-solver.log") != stored[index]["log_sha256"] or (
                sha(folder / "query.lua") != stored[index]["query_sha256"]
            ):
                raise ValueError(f"capture hashes disagree at dwell {index}")
            actual = logged_sample(folder)
        else:
            solver = SlottedXFEMM(xfemm, folder, bundle, GRID)
            actual = solver.solve(current, angle)
            if sample_record(logged_sample(folder)) != sample_record(actual):
                raise ValueError(f"raw field log disagrees at dwell {index}")
        if not np.allclose(actual.current_abc_a, current, atol=1e-12, rtol=0.0):
            raise ValueError(
                f"native excitation differs from the switching record at dwell {index}"
            )
        check_field_angle(folder, angle)
        phase_flux = np.array([row[f"flux_{p}_wb"] for p in "abc"])
        return dict(
            index=index,
            tick=int(row["tick"]),
            end_ms=1000 * row["end_s"],
            theta_deg=math.degrees(angle),
            native_mnm=1000 * actual.torque_nm,
            table_mnm=1000 * row["torque_nm"],
            max_flux_delta_mwb=1000 * float(max(abs(actual.flux_abc_wb - phase_flux))),
            query_sha256=sha(folder / "query.lua"),
            log_sha256=sha(folder / "last-solver.log"),
        )

    with ThreadPoolExecutor(max_workers=jobs) as workers:
        points = list(workers.map(probe, range(len(field))))
    if not replay:
        with (output / "endpoints.csv").open("w", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=list(points[0]))
            writer.writeheader()
            writer.writerows(points)
    summarize(run, solver_digest, output, response, field, points)


def summarize(run, solver_digest, output, response, field, points):
    """Integrate audited boundary torques on the same switching clock as the fast run."""
    case = response["config"]
    initial = logged_sample(run / "field-start")
    history = {
        "torque_nm": [p["native_mnm"] / 1000 for p in points],
        "tick": field["tick"],
        "dwell_s": field["dwell_s"],
    }
    native_means = average_torque_per_tick(
        history, initial.torque_nm, case["control_ticks"], case["sample_period_s"]
    )
    periods = [
        dict(
            tick=r["tick"],
            end_ms=r["end_ms"],
            native_mean_mnm=1000 * value,
            delta_mnm=1000 * value - r["mean_mnm"],
        )
        for r, value in zip(response["rows"], native_means, strict=True)
    ]
    tail = [
        p["native_mean_mnm"] - r["target_mnm"]
        for p, r in zip(periods[-5:], response["rows"][-5:], strict=True)
    ]
    record = dict(
        grid=GRID,
        xfemm_sha256=solver_digest,
        table_sha256=response["table_sha256"],
        input_sha256=sha(run / "input.json"),
        source_trace_sha256=sha(run / "switching.csv"),
        prescribed_states=True,
        dwell_count=len(points),
        rows=periods,
        max_mean_delta_mnm=max(abs(p["delta_mnm"]) for p in periods),
        max_flux_delta_mwb=max(p["max_flux_delta_mwb"] for p in points),
        tail_hits=sum(1 for x in tail if abs(x) <= 8),
        tail_target_errors_mnm=tail,
    )
    write_json(output / "trajectory.json", record)
    print(json.dumps({k: v for k, v in record.items() if k != "rows"}))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("run", "output"):
        parser.add_argument("--" + key, type=Path, required=True)
    parser.add_argument("--bundle", type=Path)
    parser.add_argument("--xfemm", type=Path)
    parser.add_argument("--jobs", type=int, default=2)
    parser.add_argument("--replay", action="store_true", help="verify and reduce captured logs")
    args = parser.parse_args()
    audit(args.run, args.bundle, args.xfemm, args.output, args.jobs, args.replay)

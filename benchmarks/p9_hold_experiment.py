"""Simulate the torque-screened 250 ms trajectories with three shaft measurement models."""

import argparse
import csv
import gzip
import json
import math
import os
import shutil
import tempfile
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from p9_hold_plan import HOLD_PROTOCOL, HORIZON, STUDY, operating_cases
from p9_pmsm_preflight import COMMIT, TREE_SHA256
from p9_target_loop import TABLE_SHA, TS, prepare, sha
from p9_tracking_continuation import DigitalEncoder, sensor_error
from p9_tracking_controller import TorqueMap
from p9_tracking_experiment import run_case


def speed_score(rows, speed, start, done):
    band = speed * STUDY["relative_speed_band"]
    first_tick = round(start / TS)
    points = [r for r in rows if r["tick"] > first_tick]
    errors = [float(abs(r["speed_rad_s"] - r["speed_ref_rad_s"])) for r in points]
    outside = [i for i, error in enumerate(errors) if error > band]
    expected = round(HORIZON / TS) - first_tick
    return dict(
        expected_samples=expected,
        observed_samples=len(errors),
        in_band_samples=len(errors) - len(outside),
        peak_error_rad_s=max(errors, default=None),
        rmse_rad_s=math.sqrt(math.fsum(x * x for x in errors) / len(errors)) if errors else None,
        first_outside_ms=points[outside[0]]["t_s"] * 1000 if outside else None,
        last_outside_ms=points[outside[-1]]["t_s"] * 1000 if outside else None,
        passed=done and len(errors) == expected and not outside,
    )


def sample_columns(rows):
    columns = (
        "t_s",
        "speed_ref_rad_s",
        "speed_rad_s",
        "theta_rad",
        "ideal_mechanical_angle_rad",
        "iq_a",
        "torque_nm",
        "load_nm",
        "i_a_a",
        "i_b_a",
        "i_c_a",
        "bus_v",
        "winding_c",
        "encoder_speed_rad_s",
        "torque_limited",
        "iq_reference_a",
    )
    return {k: [None if r.get(k) in (None, "") else float(r[k]) for r in rows] for k in columns}


def single_trial(args):
    table_path, upstream, target, case, speed, bits, substeps, key = args
    target.mkdir(parents=True)
    with tempfile.TemporaryDirectory(dir=target) as tmp:
        work = Path(tmp)
        table, core, tuned = prepare(table_path, work)
        encoder = DigitalEncoder(bits) if bits is not None else None
        rows, record = run_case(
            table,
            core,
            tuned,
            upstream,
            {**case, "speed_magnitude_rad_s": speed},
            "encoder_map",
            substeps,
            work,
            commissioned=TorqueMap.from_file(table_path),
            horizon_s=HORIZON,
            encoder_adapter=encoder,
        )
        trace, edges = work / record["trace_path"], work / record["edges_path"]
        with trace.open("rb") as src, (target / "trace.tsv.gz").open("wb") as dst:
            with gzip.GzipFile(filename="", mode="wb", fileobj=dst, mtime=0, compresslevel=5) as gz:
                shutil.copyfileobj(src, gz)
        edges.rename(target / "edges.npz")
    done = record["status"] == "completed"
    physical = record["bridge_summary"]
    allowed = (
        physical["edge_peak_a"] < STUDY["peak_phase_limit_a"]
        and physical["max_bus_v"] <= STUDY["bus_limit_v"]
    )
    hold = speed_score(rows, speed, STUDY["evaluation_after_s"], done)
    steady = speed_score(rows, speed, STUDY["settled_after_s"], done)
    score = dict(
        key=key,
        case=case["key"],
        angle_deg=case["initial_deg"],
        direction=case["direction"],
        load_nm=case["load_magnitude_nm"],
        speed_rad_s=speed,
        bits=bits,
        substeps=substeps,
        band_rad_s=STUDY["relative_speed_band"] * speed,
        status=record["status"],
        stop_ms=record["stop_ms"],
        completed_ticks=len(rows) - 1,
        hold=hold,
        steady=steady,
        electrical_pass=allowed,
        passed=allowed and hold["passed"],
        steady_pass=allowed and steady["passed"],
        actual_travel_deg=math.degrees(rows[-1]["theta_rad"] - rows[0]["theta_rad"]),
        reference_travel_deg=math.degrees(
            rows[-1]["ideal_mechanical_angle_rad"] - rows[0]["ideal_mechanical_angle_rad"]
        ),
        limited_after_30ms=sum(
            int(r["torque_limited"])
            for r in rows
            if r["tick"] > round(STUDY["evaluation_after_s"] / TS)
        ),
        peak_phase_a=physical["edge_peak_a"],
        peak_bus_v=physical["max_bus_v"],
        peak_winding_c=physical["peak_winding_c"],
        encoder_errors=sensor_error(rows, encoder),
        bridge_summary=physical,
        controller_config=record["controller_config"],
        bridge_config=record["bridge_config"],
        event=record["event"],
        trace=f"{key}/trace.tsv.gz",
        trace_sha256=sha(target / "trace.tsv.gz"),
        native_trace_sha256=record["trace_sha256"],
        edges=f"{key}/edges.npz",
        edges_sha256=record["edges_sha256"],
    )
    return score


def study_runs(table, upstream, target, plan_path, substeps, workers, transfer=None):
    plan = json.loads(plan_path.read_bytes())
    if (
        plan["field_sha256"] != TABLE_SHA
        or plan["protocol_sha256"] != sha(HOLD_PROTOCOL)
        or plan["protocol"] != STUDY
    ):
        raise ValueError("hold plan uses a different field or protocol")
    speed = plan["selected_speed_rad_s"]
    jobs = []
    cases = operating_cases() if transfer is None else transfer["cases"]
    resolutions = STUDY["sensor_bits"] if transfer is None else [transfer["bits"]]
    if transfer is not None and speed != transfer["frozen_speed_rad_s"]:
        raise ValueError("transfer commands must use the previously selected frozen speed")
    for c in cases:
        variants = [(speed, bits, "selected") for bits in resolutions]
        if c["key"].startswith("holdout_b_"):
            variants.append((STUDY["speeds_rad_s"][-1], None, "original"))
        for value, bits, name in variants:
            sensor = f"enc{bits}" if bits is not None else "ideal"
            key = f"{c['key']}-{name}-{sensor}"
            jobs.append((table, upstream, target / key, c, value, bits, substeps, key))
    if workers == 1:
        runs = list(map(single_trial, jobs))
    else:
        with ProcessPoolExecutor(max_workers=workers) as pool:
            runs = list(pool.map(single_trial, jobs))
    result = dict(
        schema="oeal.p9.hold-runs.v1",
        plan_sha256=sha(plan_path),
        table_sha256=TABLE_SHA,
        upstream_commit=COMMIT,
        upstream_python_tree_sha256=TREE_SHA256,
        protocol_sha256=sha(HOLD_PROTOCOL),
        substeps=substeps,
        runs=runs,
    )
    (target / "report.json").write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
    return result


def read_wave(path):
    with gzip.open(path, "rt", newline="") as stream:
        return list(csv.DictReader(stream, delimiter="\t"))


def custom(table, upstream, recipe_path, output):
    if output.exists() or output.is_symlink():
        raise ValueError("choose a new output directory for this case")
    recipe = json.loads(recipe_path.read_bytes())
    keys = {"schema", "angle_deg", "direction", "load_nm", "speed_rad_s", "bits", "substeps"}
    if set(recipe) != keys or recipe["schema"] != "oeal.p9.hold-case.v1":
        raise ValueError("expected a v1 hold case with six inputs")
    for key, lo, hi in (("angle_deg", 0, 90), ("load_nm", 0, 0.1), ("speed_rad_s", 0.01, 0.4)):
        x = recipe[key]
        if type(x) not in (int, float) or not lo <= x <= hi:
            raise ValueError(f"{key} must be in [{lo}, {hi}]")
    if any(type(recipe[k]) is not int for k in ("direction", "substeps")) or (
        recipe["direction"] not in (-1, 1)
        or recipe["substeps"] not in (1, 2)
        or recipe["bits"] not in STUDY["sensor_bits"]
        or (recipe["bits"] is not None and type(recipe["bits"]) is not int)
    ):
        raise ValueError("unsupported direction, integration step or shaft sensor")
    c = dict(
        key="custom",
        partition="custom",
        initial_deg=recipe["angle_deg"],
        direction=recipe["direction"],
        load_magnitude_nm=recipe["load_nm"],
    )
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=output.parent) as scratch:
        target = Path(scratch) / "result"
        score = single_trial(
            (
                table,
                upstream,
                target / "custom",
                c,
                recipe["speed_rad_s"],
                recipe["bits"],
                recipe["substeps"],
                "custom",
            )
        )
        result = dict(
            schema="oeal.p9.hold-result.v1",
            table_sha256=TABLE_SHA,
            recipe=recipe,
            score=score,
            channels=sample_columns(read_wave(target / score["trace"])),
        )
        (target / "workbench.json").write_text(json.dumps(result, allow_nan=False) + "\n")
        os.rename(target, output)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for k in ("table", "upstream", "output"):
        parser.add_argument("--" + k, type=Path, required=True)
    selection = parser.add_mutually_exclusive_group(required=True)
    selection.add_argument("--plan", type=Path)
    selection.add_argument("--recipe", type=Path)
    parser.add_argument("--substeps", type=int, choices=(1, 2), default=1)
    parser.add_argument("--jobs", type=int, choices=range(1, 9), default=3)
    args = parser.parse_args()
    if args.recipe:
        custom(args.table, args.upstream, args.recipe, args.output)
    else:
        study_runs(args.table, args.upstream, args.output, args.plan, args.substeps, args.jobs)

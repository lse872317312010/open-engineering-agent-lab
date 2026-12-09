"""Run the finite-pitch starts and the sparse-encoder precision and sensitivity matrix."""

import argparse
import json
import math
import shutil
import tempfile
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
from p7_cycle_plant import CyclePlant
from p9_hold_experiment import speed_score
from p9_hold_plan import operating_cases
from p9_pitch_drive import CONFIG, PROTOCOL, drive
from p9_pmsm_preflight import COMMIT, TREE_SHA256
from p9_sparse_encoder import FLUX_FIELDS, FluxEncoder, FluxFeedback, ShaftCode
from p9_target_loop import MODEL_ZERO, TABLE_SHA, TS, prepare, sha
from p9_tracking_continuation import DigitalEncoder
from p9_tracking_controller import TorqueMap
from p9_tracking_experiment import run_case

TRANSFER = PROTOCOL.with_name("p9-hold-transfer.json")


def precision_cases():
    result = {}
    for c in operating_cases() + json.loads(TRANSFER.read_bytes())["cases"]:
        _, sector, polarity = c["key"].split("_")
        result[sector.upper() + ("pos" if polarity == "positive" else "neg")] = c
    return result


def matrix():
    cases = precision_cases()
    jobs = [("precision", key, variant) for key in cases for variant in CONFIG["sensor_variants"]]
    jobs.extend(
        ("precision", key, variant)
        for key in cases
        if key.startswith(CONFIG["stress_sector"])
        for variant in CONFIG["stress_variants"]
    )
    for c in CONFIG["pitch_cases"]:
        key = c["key"]
        jobs.extend(("pitch", key, variant) for variant in CONFIG["crossing_policies"])
        if key.startswith("B"):
            jobs.append(("pitch", key, "swing14"))
    return jobs


def arrays(rows):
    channels = {}
    for name in rows[0]:
        values = [r[name] for r in rows]
        if all(v == "" or v is None for v in values):
            continue
        if name == "drive_mode":
            channels["drive_mode"] = np.asarray(
                [{"": 0, "direct": 1, "swing": 2, "cruise": 3}[v] for v in values], dtype=np.uint8
            )
        else:
            channels[name] = np.asarray(
                [math.nan if x == "" or x is None else x for x in values],
                dtype=np.int32 if name == "tick" else np.float64,
            )
    return channels


def score_pitch(data, sign):
    travel = np.rad2deg(data["theta_rad"] - data["theta_rad"][0]) * sign
    indices = np.flatnonzero(travel >= 15)
    first = int(indices[0]) if len(indices) else None
    tail = data["speed_rad_s"][first:] if first is not None else None
    return dict(
        first_ms=first * TS * 1000 if first is not None else None,
        reverse_before_deg=max(
            0.0, float(-travel[: first + 1 if first is not None else None].min())
        ),
        max_directed_deg=float(travel.max()),
        final_directed_deg=float(travel[-1]),
        forward_pitches=int(max(0, travel.max()) // 15),
        after_cross_speed_range_rad_s=[float(tail.min()), float(tail.max())]
        if first is not None
        else None,
        after_cross_mean_rad_s=float(tail.mean()) if first is not None else None,
    )


def single(args):
    table_path, upstream, target, group, c, method, substeps = args
    key = f"{group}-{c['key']}-{method}"
    target = target / key
    target.mkdir(parents=True, exist_ok=False)
    with tempfile.TemporaryDirectory(dir=target) as tmp:
        work = Path(tmp)
        if group == "pitch":
            rows, rec, edges = drive(
                table_path,
                upstream,
                work,
                c,
                "swing" if method == "swing14" else method,
                substeps,
                14 if method == "swing14" else None,
            )
            edges.save(target / "edges.npz")
        else:
            plant, core, tuned = prepare(table_path, work)
            adapter = None
            sensor = DigitalEncoder(14)
            fields = ()
            if method != "ols14":
                gain = CONFIG["flux_stress_factor"] if method == "combined" else 1.0
                resistance = CONFIG["commissioning_resistance_ohm"]
                if method in ("rplus5", "combined"):
                    resistance *= CONFIG["resistance_stress_factor"]
                observer = FluxEncoder(
                    CyclePlant(table_path, MODEL_ZERO),
                    resistance=resistance,
                    flux_gain=gain,
                    bandwidth=CONFIG["observer_bandwidth_rad_s"],
                )
                adc = CONFIG["adc_bits"] if method in ("adc12", "combined") else None

                def adapter(ctrl):
                    return FluxFeedback(ctrl, observer, adc)

                fields = FLUX_FIELDS
                sensor = ShaftCode()
            rows, rec = run_case(
                plant,
                core,
                tuned,
                upstream,
                {**c, "speed_magnitude_rad_s": CONFIG["precision_speed_rad_s"]},
                "encoder_map",
                substeps,
                work,
                commissioned=TorqueMap.from_file(table_path),
                encoder_adapter=sensor,
                controller_adapter=adapter,
                extra_diagnostics=fields,
                horizon_s=CONFIG["precision_horizon_s"],
            )
            shutil.move(work / rec["edges_path"], target / "edges.npz")
        data = arrays(rows)
        np.savez_compressed(target / "signals.npz", **data)
    done = rec["status"] == "completed"
    physical = rec["bridge_summary"]
    sampled = max(float(np.abs(data[f"i_{p}_a"]).max()) for p in "abc")
    allowed = (
        max(sampled, physical["edge_peak_a"]) < CONFIG["phase_cap_a"]
        and physical["max_bus_v"] <= CONFIG["bus_cap_v"]
    )
    grade = dict(
        key=key,
        group=group,
        case=c["key"],
        method=method,
        substeps=substeps,
        angle_deg=c["initial_deg"],
        direction=c["direction"],
        load_nm=c["load_magnitude_nm"],
        ticks=len(rows) - 1,
        completed=done,
        stop_ms=rec["stop_ms"],
        event=rec["event"],
        peak_phase_a=physical["edge_peak_a"],
        sampled_phase_a=sampled,
        peak_bus_v=physical["max_bus_v"],
        peak_winding_c=physical["peak_winding_c"],
        electrical_pass=bool(allowed),
        final_travel_deg=float(np.rad2deg(data["theta_rad"][-1] - data["theta_rad"][0])),
        initial_speed_rad_s=float(data["speed_rad_s"][0]),
        signals_sha256=sha(target / "signals.npz"),
        edges_sha256=sha(target / "edges.npz"),
    )
    if group == "precision":
        for name, after in (("hold", "acceptance_after_s"), ("steady", "steady_after_s")):
            grade[name] = speed_score(rows, CONFIG["precision_speed_rad_s"], CONFIG[after], done)
        grade["passed"] = bool(allowed and grade["hold"]["passed"])
    else:
        grade.update(score_pitch(data, c["direction"]))
        grade["passed"] = bool(
            allowed and done and grade["first_ms"] is not None and grade["reverse_before_deg"] < 15
        )
    (target / "score.json").write_text(json.dumps(grade, indent=2, allow_nan=False) + "\n")
    return grade


def run(table, upstream, output, jobs=3):
    if sha(table) != TABLE_SHA:
        raise ValueError("unexpected calibration table")
    precision = precision_cases()
    pitch = {c["key"]: c for c in CONFIG["pitch_cases"]}
    schedule = []
    for substeps in (1, 2):
        for group, key, method in matrix():
            c = (pitch if group == "pitch" else precision)[key]
            schedule.append(
                (
                    table,
                    upstream,
                    output / ("primary" if substeps == 1 else "refined"),
                    group,
                    {**c, "key": key},
                    method,
                    substeps,
                )
            )
    with ProcessPoolExecutor(max_workers=jobs) as pool:
        records = list(pool.map(single, schedule))
    for i, folder in enumerate(("primary", "refined"), 1):
        result = dict(
            schema="oeal.p9.pitch-runs.v1",
            protocol_sha256=sha(PROTOCOL),
            field_sha256=TABLE_SHA,
            upstream_commit=COMMIT,
            upstream_python_tree_sha256=TREE_SHA256,
            transfer_sha256=sha(TRANSFER),
            substeps=i,
            sample_s=TS,
            runs=[r for r in records if r["substeps"] == i],
        )
        (output / folder / "report.json").write_text(
            json.dumps(result, indent=2, allow_nan=False) + "\n"
        )


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    for k in ("table", "upstream", "output"):
        cli.add_argument("--" + k, type=Path, required=True)
    cli.add_argument("--jobs", type=int, choices=range(1, 9), default=3)
    a = cli.parse_args()
    run(a.table, a.upstream, a.output, a.jobs)

"""Check the published fundamental-wave torque port against the target SPMSM field."""

import argparse
import csv
import hashlib
import itertools
import json
import math
import re
import shutil
from collections import deque
from pathlib import Path

import numpy as np
from scipy.interpolate import CubicSpline

from oeal.transforms import clarke, park

TABLE_SHA = "12d7ca8b0b27bba017a6e02e4bb0bad0ffe0c7d48253f1d727b2ba8958af43b6"
MODEL_SHA = "7cd5ec4d0306fe3781cfa0bcf10382ad3afcc931134f1b2dddcf1b3118cf8a05"
PUBLIC_JSON_SHA = "beba1fd4ed50e8c1d13743209a7e345ecd21a0ee9e64960c22a08924511cea06"
AUDIT_SHA = "8d507e200c552d5322b4251e3d30dfabbe6abf0b25fd0faf54f19feb4441c29d"
CASES = ((0.28, 0.042), (5.28, 0.084), (7.78, 0.063), (10.28, 0.042), (3.0, 0.075), (8.5, 0.05))
D = (-0.6, 0.0, 0.6)
Q = (-1.5, 0.0, 1.5)
TS = 50e-6
TICKS = 2080
# Each row represents an instantaneous endpoint; angle is mechanical relative to P7 origin.
COLUMNS = ("theta_rad", "id_a", "iq_a", "psi_d_wb", "psi_q_wb", "field_torque_nm")


def digest(path):
    with path.open("rb") as stream:
        state = hashlib.sha256()
        for block in iter(lambda: stream.read(1 << 20), b""):
            state.update(block)
        return state.hexdigest()


def read(path):
    return json.loads(path.read_text())


def write(path, data):
    path.write_text(json.dumps(data, allow_nan=False, indent=2) + "\n")


def fundamental(id_a, iq_a, psi_d, psi_q, pairs):
    return 1.5 * pairs * (psi_d * iq_a - psi_q * id_a)


def read_grid(path):
    if digest(path) != TABLE_SHA:
        raise ValueError("expected the characterized grid0-open cycle table")
    table = read(path)
    coords = [(p["angle_deg"], p["id_a"], p["iq_a"]) for p in table["points"]]
    if (
        table["schema"] != "oeal.cycle-plant.v1"
        or table["model_sha256"] != MODEL_SHA
        or coords != list(itertools.product(range(91), D, Q))
    ):
        raise ValueError("field table grid or mesh mismatch")
    grid = []
    for (angle, d, q), p in zip(coords, table["points"], strict=True):
        psi_d, psi_q, _, torque, _, _ = p["values"]
        grid.append([math.radians(angle), d, q, psi_d, psi_q, torque])
    return table, np.asarray(grid)


def open_torque(grid):
    zero = grid[(grid[:, 1] == 0) & (grid[:, 2] == 0)]
    torque = zero[:, 5].copy()
    torque[0] = torque[-1] = (torque[0] + torque[-1]) / 2
    return CubicSpline(np.arange(91), torque, bc_type="periodic")


def score(rows, cogging, pairs):
    theta, id_a, iq_a, psi_d, psi_q, actual = rows.T
    if not np.isfinite(rows).all():
        raise ValueError("nonfinite field inputs")
    if np.max(np.abs(id_a)) > D[-1] + 1e-10 or np.max(np.abs(iq_a)) > Q[-1] + 1e-10:
        raise ValueError("field excitation exceeds the characterized grid")
    estimate = fundamental(id_a, iq_a, psi_d, psi_q, pairs)
    corrected = estimate + cogging(np.rad2deg(theta) % 90)
    metrics = {"samples": len(rows)}
    for label, predicted in (("fundamental", estimate), ("corrected", corrected)):
        error = 1000 * (predicted - actual)
        metrics[label + "_rmse_mnm"] = float(np.sqrt(np.mean(error**2)))
        metrics[label + "_peak_mnm"] = float(np.max(abs(error)))
        metrics[label + "_bias_mnm"] = float(error.mean())
    return metrics, estimate, corrected


def read_held_out(path, table, pairs, depth_m):
    if digest(path / "points.csv") != AUDIT_SHA:
        raise ValueError("expected the forty-point turn audit")
    audit = read(path / "audit.json")
    if audit["table_sha256"] != TABLE_SHA or audit["xfemm_sha256"] != table["xfemm_sha256"]:
        raise ValueError("independent captures have a different plant or solver")
    with (path / "points.csv").open() as stream:
        points = list(csv.DictReader(stream))
    rows = []
    for p in points:
        folder = path / ("end-" + p["index"])
        for name, key in (("query.lua", "query_sha256"), ("last-solver.log", "log_sha256")):
            if digest(folder / name) != p[key]:
                raise ValueError("held-out native field capture SHA mismatch")
        query = (folder / "query.lua").read_text()
        angle = float(re.search(r'mi_modifyboundprop\("bc_ag2",10,([^)]+)\)', query)[1])
        theta = math.radians(angle - 22.5)
        frame = table["electrical_zero_rad"] + pairs * theta
        logs = (folder / "last-solver.log").read_text().splitlines()
        (line,) = [s[5:] for s in logs if s.startswith("OEAL ")]
        vals = np.asarray(line.split(), dtype=float)
        currents = [
            float(re.search(rf'mi_modifycircprop\("Circs{i}",1,([^)]+)\)', query)[1])
            for i in range(3)
        ]
        if (
            len(vals) != 12
            or vals[-1] != 1.0
            or not np.array_equal(vals[:3], currents)
            or abs(sum(currents)) > 1e-10
            or not np.isfinite(vals).all()
        ):
            raise ValueError("unexpected three-wire capture or native unit depth")
        # The mesh uses one metre of axial depth. Phase linkages and torque scale to 50 mm.
        d, q = park(*clarke(*currents)[:2], frame)
        pd, pq = park(*clarke(*(depth_m * vals[3:6]))[:2], frame)
        torque = depth_m * vals[6]
        if abs(torque * 1000 - float(p["native_mnm"])) > 1e-9:
            raise ValueError("native torque normalization disagrees with original audit")
        rows.append([theta, d, q, pd, pq, torque])
    return np.asarray(rows)


def extract_ticks(path, zero, pairs):
    rows = []
    checks = dict(
        dq_current_max_a=0.0, ab_flux_max_wb=0.0, torque_frame_max_nm=0.0, zero_current_max_a=0.0
    )
    with path.open() as stream:
        for tick, group in itertools.groupby(csv.DictReader(stream), key=lambda r: int(r["tick"])):
            endpoint = deque(group, maxlen=1)[0]
            if tick != len(rows) or abs(float(endpoint["end_s"]) - (tick + 1) * TS) > 1e-10:
                raise ValueError("unexpected tick sequence or endpoint")
            theta = float(endpoint["theta_rad"])
            frame = zero + pairs * theta
            ia, ib, i0 = clarke(*(float(endpoint[f"i_{p}_a"]) for p in "abc"))
            fa, fb, _ = clarke(*(float(endpoint[f"flux_{p}_wb"]) for p in "abc"))
            d, q = park(ia, ib, frame)
            pd, pq = park(fa, fb, frame)
            checks["dq_current_max_a"] = max(
                checks["dq_current_max_a"],
                abs(d - float(endpoint["id_a"])),
                abs(q - float(endpoint["iq_a"])),
            )
            checks["ab_flux_max_wb"] = max(
                checks["ab_flux_max_wb"],
                abs(fa - float(endpoint["flux_alpha_wb"])),
                abs(fb - float(endpoint["flux_beta_wb"])),
            )
            checks["zero_current_max_a"] = max(checks["zero_current_max_a"], abs(i0))
            checks["torque_frame_max_nm"] = max(
                checks["torque_frame_max_nm"],
                abs(fundamental(d, q, pd, pq, pairs) - fundamental(ia, ib, fa, fb, pairs)),
            )
            rows.append([theta, d, q, pd, pq, float(endpoint["torque_nm"])])
    if len(rows) != TICKS or max(checks.values()) > 1e-9:
        raise ValueError(f"target sampling or transform check failed: {len(rows)}, {checks}")
    return np.asarray(rows), checks


def extract(model, audit, native, evidence):
    evidence.mkdir(parents=True, exist_ok=True)
    table, _ = read_grid(model / "cycle-plant.json")
    shutil.copy(model / "cycle-plant.json", evidence)
    geometry = read(model / "SPMSM_001.json")
    if digest(model / "SPMSM_001.json") != PUBLIC_JSON_SHA:
        raise ValueError("public geometry identity mismatch")
    shutil.copy(model / "SPMSM_001.json", evidence)
    depth, pairs = geometry["stator"]["L1"], geometry["stator"]["winding"]["p"]
    if (pairs, depth) != (4, 0.05):
        raise ValueError("target winding or active stack length mismatch")
    # Keep original logs for the forty independent native captures in the compact replay.
    hold = evidence / "turn-audit"
    hold.mkdir(exist_ok=True)
    for name in ("points.csv", "audit.json"):
        shutil.copy(audit / name, hold)
    for folder in sorted(audit.glob("end-*")):
        target = hold / folder.name
        target.mkdir(exist_ok=True)
        for name in ("query.lua", "last-solver.log"):
            shutil.copy(folder / name, target)
    read_held_out(hold, table, pairs, depth)
    cases = []
    setup = None
    for angle, load in CASES:
        slug = f"powered-a{angle}-l{load}-s1"
        run = native / slug
        protocol_path = run / "effective-protocol.json"
        protocol = read(protocol_path)
        summary = read(run / "startup.json")
        current_setup = {
            key: protocol[key]
            for key in (
                "commissioned_flux",
                "dc_bus_v",
                "sample_period_s",
                "reference_current_limit_a",
                "initial_speed_rad_s",
                "initial_stator_temp_c",
                "rotor_inertia_kg_m2",
            )
        }
        if setup is not None and current_setup != setup:
            raise ValueError("six incumbent cases must share plant and control setup")
        setup = current_setup
        if (
            summary["table_sha256"] != TABLE_SHA
            or summary["field_substeps"] != 1
            or summary["off_tick"] is not None
            or abs(summary["end_s"] - TS * TICKS) > 1e-14
            or summary["protocol_sha256"] != digest(protocol_path)
            or abs(math.degrees(protocol["initial_theta_mechanical_rad"]) - angle) > 1e-9
            or protocol["sample_period_s"] != TS
            or protocol["load_schedule"][-1][1] != load
        ):
            raise ValueError(f"wrong powered-case provenance: {slug}")
        rows, checks = extract_ticks(run / "switching.csv", table["electrical_zero_rad"], pairs)
        filename = slug + ".npy"
        np.save(evidence / filename, rows, allow_pickle=False)
        cases.append(
            dict(
                case=slug,
                angle_deg=angle,
                load_nm=load,
                file=filename,
                endpoints_sha256=digest(evidence / filename),
                trace_sha256=digest(run / "switching.csv"),
                frame_checks=checks,
                protocol_sha256=summary["protocol_sha256"],
            )
        )
    write(
        evidence / "manifest.json",
        dict(
            pairs=pairs,
            depth_m=depth,
            public_geometry_sha256=PUBLIC_JSON_SHA,
            table_sha256=TABLE_SHA,
            electrical_zero_rad=table["electrical_zero_rad"],
            tick_columns=COLUMNS,
            cases=cases,
            target_setup=setup,
        ),
    )


def run(evidence, output):
    manifest = read(evidence / "manifest.json")
    table, grid = read_grid(evidence / "cycle-plant.json")
    pairs, depth = manifest["pairs"], manifest["depth_m"]
    if (pairs, depth, digest(evidence / "SPMSM_001.json")) != (4, 0.05, PUBLIC_JSON_SHA):
        raise ValueError("unexpected target geometry in compact evidence")
    if [(c["angle_deg"], c["load_nm"]) for c in manifest["cases"]] != list(CASES):
        raise ValueError("incomplete six-case input")
    held = read_held_out(evidence / "turn-audit", table, pairs, depth)
    cogging = open_torque(grid)
    groups = {}
    cases = []
    traces = []
    for c in manifest["cases"]:
        path = evidence / c["file"]
        if digest(path) != c["endpoints_sha256"]:
            raise ValueError("compact endpoint checksum mismatch")
        rows = np.load(path, allow_pickle=False)
        if rows.shape != (TICKS, len(COLUMNS)):
            raise ValueError("incomplete tick evidence")
        traces.append(rows)
        metrics = score(rows, cogging, pairs)[0]
        cases.append(
            dict(
                case=c["case"],
                angle_deg=c["angle_deg"],
                load_nm=c["load_nm"],
                metrics=metrics,
                frame_checks=c["frame_checks"],
            )
        )
    ticks = np.concatenate(traces)
    for key, rows in (("grid", grid), ("held_out", held), ("ticks", ticks)):
        groups[key] = score(rows, cogging, pairs)[0]
    zeros = grid[(grid[:, 1] == 0) & (grid[:, 2] == 0)]

    def bounds(values):
        return [float(np.min(values)), float(np.max(values))]

    report = dict(
        schema="oeal.p9.target-torque-port.v1",
        doi="10.1109/ECCE50734.2022.9947858",
        equations=["2d", "7d"],
        source_parameters={
            "pole_pairs": 3,
            "rs_ohm": 3.6,
            "ld_h": 0.036,
            "lq_h": 0.051,
            "pm_flux_wb": 0.55,
            "inertia_kg_m2": 0.015,
            "rated_torque_nm": 14.0,
            "rated_speed_rpm": 1500,
            "rated_current_peak_a": math.sqrt(2) * 4.3,
            "rated_line_neutral_voltage_peak_v": math.sqrt(2 / 3) * 370,
            "source": "Table I, 2.2 kW IPMSM",
        },
        field_oracle_inputs=["stator_flux", "rotor_angle_for_T0"],
        candidate_closes_target_loop=False,
        scope="Offline torque-port model evaluation on SPMSM_001",
        groups=groups,
        cases=cases,
        tick_period_s=TS,
        tick_time_span_s=[TS, TICKS * TS],
        evidence_manifest_sha256=digest(evidence / "manifest.json"),
        field_table_sha256=TABLE_SHA,
        xfemm_sha256=table["xfemm_sha256"],
        independent_points_csv_sha256=AUDIT_SHA,
        tick_id_range_a=bounds(ticks[:, 1]),
        tick_iq_range_a=bounds(ticks[:, 2]),
        target_setup=manifest["target_setup"],
        target_pole_pairs=pairs,
        stack_length_m=depth,
        electrical_zero_rad=table["electrical_zero_rad"],
        zero_current_torque_range_mnm=bounds(zeros[:, 5] * 1000),
        zero_current_flux_range_wb=bounds(np.hypot(zeros[:, 3], zeros[:, 4])),
        open_circuit_profile=[
            dict(angle_deg=i, torque_mnm=float(x * 1000)) for i, x in enumerate(zeros[:, 5])
        ],
        held_out_points=[
            dict(
                angle_deg=math.degrees(r[0]),
                id_a=r[1],
                iq_a=r[2],
                field_mnm=1000 * r[5],
                fundamental_mnm=1000 * f,
                corrected_mnm=1000 * c,
            )
            for r, f, c in zip(held, *score(held, cogging, pairs)[1:], strict=True)
        ],
    )
    write(output, report)
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--evidence", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument(
        "--extract", action="store_true", help="regenerate from the native P7 files"
    )
    for option in ("model", "audit", "native"):
        parser.add_argument("--" + option, type=Path)
    args = parser.parse_args()
    if args.extract:
        if any(p is None for p in (args.model, args.audit, args.native)):
            parser.error("--extract requires --model, --audit and --native")
        extract(args.model, args.audit, args.native, args.evidence)
    run(args.evidence, args.output)

"""Verify eight direct xfemm field solves at the signed held-out tracking commands."""

import argparse
import csv
import hashlib
import json
import math
import re
import tempfile
import zipfile
from pathlib import Path

import numpy as np
from p7_cycle_plant import CyclePlant
from p7_live_slotted import DEPTH_M, MODEL_FILE, MODELS, ORIGIN_DEG, POLE_PAIRS, SlottedXFEMM
from p9_tracking_plan import PROTOCOL, TABLE_SHA, digest, planned_cases

from oeal.transforms import clarke, inverse_clarke, inverse_park, park

EVIDENCE = Path(__file__).with_name("assets") / "p9-tracking-field-witness.zip"
EVIDENCE_SHA = "6d78111d139d9bf6927f0822a3c07a0b4cad64a4aec06b16411fda63d328be19"
TICKS = (240, 600)
GRID = "grid0-open"


def parse_native(query, log, theta, phases):
    """Check the excitation and convert native planar flux and torque to the target stack."""
    angle = re.findall(r'^mi_modifyboundprop\("bc_ag2",10,([^)]+)\)$', query, re.M)
    currents = re.findall(r'^mi_modifycircprop\("Circs([012])",1,([^)]+)\)$', query, re.M)
    if (
        len(angle) != 1
        or abs(float(angle[0]) - (ORIGIN_DEG + math.degrees(theta))) > 1e-11
        or [p for p, _ in currents] != list("012")
        or not np.allclose(phases, [float(i) for _, i in currents], rtol=0, atol=1e-12)
        or "torque=mo_blockintegral(22)" not in query
    ):
        raise ValueError("captured trajectory and actual FEMM rotor/phase/torque query disagree")
    records = [s[5:].split() for s in log.splitlines() if s.startswith("OEAL ")]
    if len(records) != 1 or len(records[0]) != 12:
        raise ValueError("expected exactly one numerical record from a native query")
    x = np.array(records[0], dtype=float)
    if (
        not np.isfinite(x).all()
        or x[-1] != 1.0
        or min(x[-3:-1]) <= 0
        or not np.allclose(phases, x[:3], rtol=0, atol=1e-12)
    ):
        raise ValueError("invalid native phase readback, mesh count or planar depth")
    return DEPTH_M * x[3:6], float(DEPTH_M * x[6]), int(x[9]), int(x[10])


def witness(point, trace_rows, model, archive, rerun_native, scratch):
    case, tick, folder = point["case"], point["tick"], point["folder"]
    row = trace_rows[tick]
    if int(row["tick"]) != tick or abs(float(row["t_s"]) - tick * 0.00005) > 1e-12:
        raise ValueError("preselected witness time missing from planning curve")
    theta, q = float(row["theta_ref_rad"]), float(row["iq_ref_a"])
    frame = model.zero + POLE_PAIRS * theta
    current_ab = np.asarray(inverse_park(0.0, q, frame))
    phases = inverse_clarke(*current_ab)
    query = archive.read(folder + "/query.lua")
    log = archive.read(folder + "/last-solver.log")
    if (
        hashlib.sha256(query).hexdigest() != point["native_query_sha256"]
        or hashlib.sha256(log).hexdigest() != point["native_log_sha256"]
    ):
        raise ValueError("native query or result digest mismatch")
    native_flux, native_torque, nodes, elements = parse_native(
        query.decode(), log.decode(), theta, phases
    )
    mapped = model.sample(current_ab, theta)
    target = float(row["required_nm"])
    if abs(mapped.torque_nm - target) > 1e-10:
        raise ValueError("table at the prescribed inverse current disagrees with the plan")
    center = float(row["margin_nm"])
    reserve = float(row["corridor_margin_nm"])
    if reserve <= 0 or reserve > center + 1e-12:
        raise ValueError("expected a positive local corridor reserve")
    # Linkage comparison includes the original abc common-mode. Alpha/beta and dq discard it.
    af, bf, zero_flux = clarke(*native_flux)
    am, bm, mapped_zero = clarke(*mapped.flux_abc_wb)
    pd, pq = park(af, bf, frame)
    md, mq = park(am, bm, frame)
    diff = native_torque - mapped.torque_nm
    record = dict(
        case=case,
        tick=tick,
        t_ms=tick * 0.05,
        theta_rad=theta,
        theta_deg=math.degrees(theta),
        id_a=0.0,
        iq_a=q,
        ia_a=phases[0],
        ib_a=phases[1],
        ic_a=phases[2],
        planned_torque_nm=target,
        table_torque_nm=mapped.torque_nm,
        native_torque_nm=native_torque,
        torque_diff_nm=diff,
        center_margin_nm=center,
        corridor_margin_nm=reserve,
        abs_diff_over_corridor_margin=abs(diff) / reserve,
        abs_diff_below_corridor_margin=abs(diff) < reserve,
        native_d_flux_wb=pd,
        native_q_flux_wb=pq,
        table_d_flux_wb=md,
        table_q_flux_wb=mq,
        flux_ab_error_wb=math.hypot(af - am, bf - bm),
        flux_abc_max_error_wb=float(max(abs(native_flux - mapped.flux_abc_wb))),
        native_flux_zero_wb=zero_flux,
        table_flux_zero_wb=mapped_zero,
        nodes=nodes,
        elements=elements,
        native_query_sha256=point["native_query_sha256"],
        native_log_sha256=point["native_log_sha256"],
        native_solution_sha256=point["native_solution_sha256"],
    )
    if rerun_native is not None:
        driver = SlottedXFEMM(rerun_native, scratch / folder, scratch, GRID)
        repeat = driver.solve(phases, theta)
        record.update(
            repeat_torque_nm=repeat.torque_nm,
            repeat_minus_archived_torque_nm=repeat.torque_nm - native_torque,
            repeat_max_phase_flux_diff_wb=float(max(abs(repeat.flux_abc_wb - native_flux))),
            repeat_query_identical=(driver.folder / "query.lua").read_bytes() == query,
            repeat_solution_sha256=digest(driver.folder / "trial.ans"),
        )
    return record


def run(table_path, plan, output, rerun_native=None):
    if digest(table_path) != TABLE_SHA or digest(EVIDENCE) != EVIDENCE_SHA:
        raise ValueError("unexpected FEM evidence archive or characterized field table")
    model = CyclePlant(table_path, json.loads(table_path.read_bytes())["electrical_zero_rad"])
    output.mkdir(parents=True, exist_ok=True)
    rows = []
    with zipfile.ZipFile(EVIDENCE) as archive, tempfile.TemporaryDirectory(dir=output) as tmp:
        manifest = json.loads(archive.read("manifest.json"))
        if manifest["table_sha256"] != TABLE_SHA or manifest["protocol_sha256"] != digest(PROTOCOL):
            raise ValueError("native evidence uses different grid or protocol")
        fem = archive.read(GRID + "/" + MODEL_FILE)
        if hashlib.sha256(fem).hexdigest() != MODELS[GRID]:
            raise ValueError("wrong native mesh input")
        scratch = Path(tmp)
        if rerun_native is not None:
            path = scratch / GRID / MODEL_FILE
            path.parent.mkdir(parents=True)
            path.write_bytes(fem)
        expected = [
            (c["key"], tick)
            for c in planned_cases()
            if c["partition"] == "held_out"
            for tick in TICKS
        ]
        if [(p["case"], p["tick"]) for p in manifest["points"]] != expected:
            raise ValueError("held-out mesh witness rows must contain all eight declared samples")
        traces = {}
        for p in manifest["points"]:
            case = p["case"]
            if case not in traces:
                trace = plan / (case + ".tsv")
                if digest(trace) != p["plan_trace_sha256"]:
                    raise ValueError("planning waveform differs from the frozen native excitation")
                with trace.open() as stream:
                    traces[case] = list(csv.DictReader(stream, delimiter="\t"))
            rows.append(witness(p, traces[case], model, archive, rerun_native, scratch))
    report = dict(
        schema="oeal.p9.tracking-field-witness.v1",
        field_table_sha256=TABLE_SHA,
        protocol_sha256=manifest["protocol_sha256"],
        evidence_sha256=EVIDENCE_SHA,
        native_solver_commit=manifest["solver_revision"],
        native_solver_sha256=manifest["solver_sha256"],
        native_fem_sha256=manifest["fem_sha256"],
        stack_length_m=DEPTH_M,
        native_planar_depth_m=1.0,
        fem_angle_offset_deg=ORIGIN_DEG,
        electrical_zero_rad=model.zero,
        pole_pairs=POLE_PAIRS,
        points=rows,
        samples=len(rows),
        peak_abs_torque_diff_nm=max(abs(r["torque_diff_nm"]) for r in rows),
        torque_rmse_nm=math.sqrt(math.fsum(r["torque_diff_nm"] ** 2 for r in rows) / len(rows)),
        max_flux_ab_error_wb=max(r["flux_ab_error_wb"] for r in rows),
        max_flux_abc_error_wb=max(r["flux_abc_max_error_wb"] for r in rows),
        largest_error_fraction_of_local_reserve=max(
            r["abs_diff_over_corridor_margin"] for r in rows
        ),
        points_with_error_below_own_local_reserve=sum(
            r["abs_diff_below_corridor_margin"] for r in rows
        ),
        repeat_solver_sha256=digest(rerun_native) if rerun_native else None,
        scope="Direct new static FEM states of the same target geometry, material and mesh",
    )
    with (output / "points.tsv").open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]), delimiter="\t")
        writer.writeheader()
        writer.writerows(rows)
    report["points_sha256"] = digest(output / "points.tsv")
    (output / "report.json").write_text(json.dumps(report, allow_nan=False, indent=2) + "\n")
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("table", "plan", "output"):
        parser.add_argument("--" + key, type=Path, required=True)
    parser.add_argument(
        "--rerun-native", type=Path, help="optionally repeat eight native femmcli solves"
    )
    args = parser.parse_args()
    run(args.table, args.plan, args.output, args.rerun_native)

"""Independently replay the first 16 V crossing dwell on the finer native magnetic mesh."""

import argparse
import csv
import json
import shutil
from pathlib import Path

import numpy as np
from p7_live_coupling import MotorState, advance
from p7_live_slotted import NATIVE_GRIDS, SlottedXFEMM
from p7_local_field_table import sha
from p7_slotted_reversal_report import check_field_angle, logged_sample, sample_record

from oeal.transforms import clarke, inverse_clarke


def replay(run, protocol, model, solver, output):
    meta = json.loads((run / "startup.json").read_bytes())
    case = json.loads(protocol.read_bytes())
    if meta["protocol_sha256"] != sha(protocol) or meta["solver_sha256"] != sha(solver):
        raise ValueError("protocol or solver identity mismatch")
    esr = meta.get("frontend", {}).get("esr_ohm", 0)
    if meta["sink"] or meta["capacitance_uf"] is None:
        raise ValueError("choose a capacitor-only run")
    with (run / "switching.csv").open() as stream:
        rows = [{k: float(v) for k, v in row.items()} for row in csv.DictReader(stream)]
    index = next(
        (i for i, r in enumerate(rows) if max(r.get("bus_start_v", 0), r["bus_v"]) > 16), None
    )
    if not index:
        raise ValueError("requires a 16 V crossing with a recorded preceding dwell")
    prev, row = rows[index - 1 : index + 1]
    if row.get("chopper_on", 0):
        raise ValueError("crossing dwell must have an open discharge switch for native replay")
    abc = np.array([prev[f"i_{p}_a"] for p in "abc"])
    gates = np.array([row[f"gate_{p}"] for p in "abc"])
    blank = np.array([row[f"blank_{p}"] for p in "abc"], dtype=bool)
    rails = np.where(blank, np.where(abc == 0, gates, abc < 0), gates)
    dev = case["bridge"]
    drop = np.where(blank, -np.sign(abc) * dev["diode_drop_v"], -abc * dev["on_resistance_ohm"])
    cap = meta["capacitance_uf"] * 1e-6
    dt = row["dwell_s"]

    initial_cap_v = prev.get("cap_v", prev["bus_v"])

    def cap_current(ab):
        return -(rails @ (abc + inverse_clarke(*ab))) / 2

    def mid(ab):
        return initial_cap_v + (dt / (2 * cap) + esr) * cap_current(ab)

    def voltage(ab):
        return np.asarray(clarke(*(rails * mid(ab) + drop))[:2])

    output.mkdir(parents=True, exist_ok=False)
    field = SlottedXFEMM(solver, output / "solver", model, "grid1-open")
    ab = np.asarray(clarke(*abc)[:2])
    state = MotorState(
        ab, prev["theta_rad"], prev["speed_rad_s"], field.solve(abc, prev["theta_rad"])
    )

    def sample(ab, theta):
        return field.solve(inverse_clarke(*ab), theta)

    # Commissioned inductance sets the Newton preconditioner; every residual uses native flux.
    ids = case["commissioned_flux"]
    tangent = np.eye(2) * (ids["ld_h"] + ids["lq_h"]) / 2
    new = advance(
        state,
        dt,
        voltage(ab),
        row["resistance_ohm"],
        row["load_nm"],
        case["rotor_inertia_kg_m2"],
        case["viscous_damping_nm_per_rad_s"],
        tangent,
        sample,
        flux_tolerance=case["flux_residual_tolerance_wb"],
        speed_tolerance=case["speed_residual_tolerance_rad_s"],
        pole_pairs=4,
        voltage_from_current=voltage,
    ).state
    if mid(new.current_ab_a) <= meta["source_v"] or row["source_a"] != 0:
        raise ValueError("the blocking source assumption failed")
    check_field_angle(field.folder, new.theta_rad)
    if sample_record(new.field) != sample_record(logged_sample(field.folder)):
        raise ValueError("native field log mismatch")
    for name in ("last-solver.log", "query.lua"):
        shutil.copyfile(field.folder / name, output / name)
    amps = cap_current(new.current_ab_a)
    endpoint = initial_cap_v + (dt / cap + esr) * amps
    report = dict(
        start_s=row["start_s"],
        start_cap_v=initial_cap_v,
        esr_ohm=esr,
        native_start_terminal_v=initial_cap_v + esr * amps,
        table_start_terminal_v=row.get("bus_start_v", prev["bus_v"]),
        native_end_cap_v=initial_cap_v + dt * amps / cap,
        table_end_cap_v=row.get("cap_v", row["bus_v"]),
        end_s=row["end_s"],
        start_v=prev["bus_v"],
        native_v=endpoint,
        table_v=row["bus_v"],
        native_a=new.field.current_abc_a.tolist(),
        table_a=[row[f"i_{p}_a"] for p in "abc"],
        native_torque_nm=new.field.torque_nm,
        table_torque_nm=row["torque_nm"],
        model_sha256=NATIVE_GRIDS["grid1-open"],
        solves=field.attempts,
        switching_sha256=sha(run / "switching.csv"),
        solver_sha256=sha(solver),
    )
    (output / "review.json").write_text(json.dumps(report, indent=2, allow_nan=False) + "\n")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("run", "protocol", "model", "solver", "output"):
        p.add_argument(name, type=Path)
    a = p.parse_args()
    replay(a.run, a.protocol, a.model, a.solver, a.output)

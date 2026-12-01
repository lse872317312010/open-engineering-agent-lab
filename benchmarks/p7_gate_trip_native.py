"""Replay the initial unchanged diode conduction interval with a finer native magnetic mesh."""

import argparse
import json
import shutil
from pathlib import Path

import numpy as np
from p7_live_coupling import MotorState, advance
from p7_live_slotted import NATIVE_GRIDS, SlottedXFEMM
from p7_local_field_table import sha
from p7_slotted_reversal_report import check_field_angle, logged_sample, sample_record

from oeal.transforms import clarke, inverse_clarke


def replay(result, trip, model, solver, output, steps):
    r, t = (json.loads(p.read_text()) for p in (result, trip))
    if t["source_sha256"] != sha(result) or t["table_sha256"] != r["table_sha256"]:
        raise ValueError("trip and source run identities differ")
    if not 0 < steps < len(t["samples"]):
        raise ValueError("choose a nonempty post-cutoff interval")
    if not t["off_tick"]:
        raise ValueError("native replay requires a nonzero three-diode current at cutoff")
    config = r["config"]
    summary = json.loads((result.parent / "run/summary.json").read_text())
    dwell = r["signals"]["dwell"]
    idx = np.searchsorted(dwell["tick"], t["off_tick"]) - 1
    theta = dwell["theta_rad"][idx]
    abc = np.asarray([dwell[f"i_{p}_a"][idx] for p in "abc"])
    if not np.allclose(abc, t["off_current_a"], atol=1e-10, rtol=0):
        raise ValueError("initial phase currents disagree")
    mode = np.sign(abc)
    bridge = config["bridge"]
    bus = config["dc_bus_v"]
    if 0 in mode or any(not np.array_equal(s["mode"], mode) for s in t["samples"][1 : steps + 1]):
        raise ValueError("select a three-diode interval before commutation")

    def voltage_at(midpoint):
        poles = np.where(mode > 0, -bridge["diode_drop_v"], midpoint + bridge["diode_drop_v"])
        return np.array(clarke(*poles)[:2])

    settings = t.get("settings", {})
    cap_uf = settings.get("capacitance_uf")
    sink = settings.get("sink_v")
    dt = t["dt_us"] * 1e-6
    output.mkdir(parents=True)
    field = SlottedXFEMM(solver, output / "solver", model, "grid1-open")
    state = MotorState(
        np.array(clarke(*abc)[:2]), theta, dwell["speed_rad_s"][idx], field.solve(abc, theta)
    )

    def sample(ab, theta):
        return field.solve(inverse_clarke(*ab), theta)

    checks = []
    for i, s in enumerate(t["samples"][: steps + 1]):
        if i:
            load = next(
                v
                for tick, v in reversed(config["load_schedule"])
                if tick * config["sample_period_s"]
                <= (s["t_ms"] - t["dt_us"] / 1000) / 1000 + 1e-12
            )
            old_bus = bus
            old_return = -sum(state.field.current_abc_a[mode < 0])

            def bus_midpoint(ab, old_bus=old_bus, old_return=old_return):
                new_return = -sum(np.array(inverse_clarke(*ab))[mode < 0])
                free_mid = old_bus + dt * (old_return + new_return) / (4 * cap_uf * 1e-6)
                if sink is None or free_mid <= sink:
                    return free_mid
                factor = dt / (2 * cap_uf * 1e-6 * settings["series_ohm"])
                return (free_mid + factor * sink) / (1 + factor)

            state = advance(
                state,
                t["dt_us"] * 1e-6,
                voltage_at(old_bus),
                dwell["resistance_ohm"][idx],
                load,
                config["rotor_inertia_kg_m2"],
                config["viscous_damping_nm_per_rad_s"],
                np.array(summary["flux_tangent_ab_h"]),
                sample,
                flux_tolerance=config["flux_residual_tolerance_wb"],
                speed_tolerance=config["speed_residual_tolerance_rad_s"],
                pole_pairs=summary["pole_pairs"],
                voltage_from_current=(lambda ab: voltage_at(bus_midpoint(ab))) if cap_uf else None,
            ).state
            if cap_uf:
                bus = 2 * bus_midpoint(state.current_ab_a) - old_bus
        if not np.array_equal(np.sign(state.field.current_abc_a), mode):
            raise ValueError("native model commutated inside the replay interval")
        if sample_record(state.field) != sample_record(logged_sample(field.folder)):
            raise ValueError("native solve and log disagree")
        check_field_angle(field.folder, state.theta_rad)
        folder = output / f"step-{i}"
        folder.mkdir()
        for f in ("query.lua", "last-solver.log"):
            shutil.copyfile(field.folder / f, folder / f)
        checks.append(
            dict(
                time_ms=s["t_ms"],
                native_a=state.field.current_abc_a.tolist(),
                table_a=s["abc_a"],
                native_torque_nm=state.field.torque_nm,
                table_torque_nm=s["torque_nm"],
            )
        )
        if "bus_v" in s:
            checks[-1].update(native_bus_v=bus, table_bus_v=s["bus_v"])
    data = dict(
        samples=checks,
        grid="grid1-open",
        model_sha256=NATIVE_GRIDS["grid1-open"],
        solver_sha256=sha(solver),
        trip_sha256=sha(trip),
        source_sha256=sha(result),
        native_solves=field.attempts,
    )
    (output / "review.json").write_text(json.dumps(data, indent=2) + "\n")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for k in ("result", "trip", "model", "solver", "output"):
        p.add_argument(k, type=Path)
    p.add_argument("--steps", type=int, default=4)
    args = p.parse_args()
    replay(args.result, args.trip, args.model, args.solver, args.output, args.steps)

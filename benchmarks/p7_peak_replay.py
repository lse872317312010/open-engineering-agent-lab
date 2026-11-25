"""Replay the gate sequence of the worst phase-current period on a native SPMSM field."""

import argparse
import json
import shutil
from pathlib import Path

import numpy as np
from check_p7_live_field_loop import check_run
from p7_bridge import pole_voltages
from p7_live_coupling import MotorState, advance
from p7_live_slotted import NATIVE_GRIDS, SlottedXFEMM
from p7_local_field_table import sha
from p7_slotted_reversal_report import check_field_angle, logged_sample, sample_record

from oeal.transforms import clarke, inverse_clarke


def replay(run, bundle, xfemm, grid, output):
    case, summary, _, field = check_run(run, require_acceptance=False)
    if summary.get("transient_field") != "cycle-field-table":
        raise ValueError("expected a complete periodic-field run")
    phase_keys = ["i_a_a", "i_b_a", "i_c_a"]
    peak = np.max(np.abs(np.stack([field[key] for key in phase_keys])), axis=0)
    tick = int(field["tick"][np.argmax(peak)])
    ids = np.flatnonzero(field["tick"] == tick)
    if ids[0] == 0:
        raise ValueError("expected peak after the startup period")
    output.mkdir(parents=True)
    solver = SlottedXFEMM(xfemm, output / "solver", bundle, grid)
    previous = field[ids[0] - 1]
    amps = [previous[key] for key in phase_keys]
    ab = np.asarray(clarke(*amps)[:2])
    state = MotorState(
        ab,
        previous["theta_rad"],
        previous["speed_rad_s"],
        solver.solve(amps, previous["theta_rad"]),
    )
    tangent = np.asarray(summary["flux_tangent_ab_h"])

    def sample(currents, theta):
        return solver.solve(inverse_clarke(*currents), theta)

    def archive(point, number):
        folder = output / f"dwell-{number:02d}"
        folder.mkdir()
        if sample_record(point.field) != sample_record(logged_sample(solver.folder)):
            raise ValueError("native log and accepted solution disagree")
        check_field_angle(solver.folder, point.theta_rad)
        for name in ("last-solver.log", "query.lua"):
            shutil.copyfile(solver.folder / name, folder / name)

    archive(state, 0)
    samples = []
    for number, i in enumerate(ids, start=1):
        row = field[i]
        gates = [row[f"gate_{p}"] for p in "abc"]
        voltage = np.asarray(clarke(*gates)[:2]) * case["dc_bus_v"]
        recorded = voltage
        if "bridge" in case:
            blank = [row[f"blank_{p}"] for p in "abc"]
            prior = [field[i - 1][k] for k in phase_keys]
            recorded = np.asarray(
                clarke(*pole_voltages(gates, blank, prior, case["dc_bus_v"], case["bridge"]))[:2]
            )
            voltage = np.asarray(
                clarke(
                    *pole_voltages(
                        gates, blank, state.field.current_abc_a, case["dc_bus_v"], case["bridge"]
                    )
                )[:2]
            )
        if not np.allclose(recorded, [row["v_alpha_v"], row["v_beta_v"]], atol=1e-12, rtol=0):
            raise ValueError("gate sequence and applied voltage disagree")
        step = advance(
            state,
            row["dwell_s"],
            voltage,
            row["resistance_ohm"],
            row["load_nm"],
            case["rotor_inertia_kg_m2"],
            case["viscous_damping_nm_per_rad_s"],
            tangent,
            sample,
            flux_tolerance=case["flux_residual_tolerance_wb"],
            speed_tolerance=case["speed_residual_tolerance_rad_s"],
            pole_pairs=summary["pole_pairs"],
        )
        state = step.state
        archive(state, number)
        samples.append(
            dict(
                end_ms=row["end_s"] * 1000,
                abc_a=state.field.current_abc_a.tolist(),
                table_abc_a=[row[k] for k in phase_keys],
                native_mnm=state.field.torque_nm * 1000,
                table_mnm=row["torque_nm"] * 1000,
                flux_residual_wb=step.flux_residual_wb,
                speed_residual_rad_s=step.speed_residual_rad_s,
            )
        )
    result = dict(
        tick=tick,
        start_ms=previous["end_s"] * 1000,
        grid=grid,
        native_solves=solver.attempts,
        model_sha256=NATIVE_GRIDS[grid],
        solver_sha256=sha(xfemm),
        source_sha256=sha(run / "switching.csv"),
        input_sha256=sha(run / "input.json"),
        native_peak_a=max(abs(v) for s in samples for v in s["abc_a"]),
        table_peak_a=float(np.max(peak[ids])),
        samples=samples,
    )
    (output / "peak.json").write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
    print(grid, tick, result["native_peak_a"], result["table_peak_a"], flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("run", "bundle", "xfemm", "output"):
        parser.add_argument("--" + key, type=Path, required=True)
    parser.add_argument("--grid", choices=NATIVE_GRIDS, required=True)
    args = parser.parse_args()
    replay(args.run, args.bundle, args.xfemm, args.grid, args.output)

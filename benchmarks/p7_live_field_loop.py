"""Run the open PMSM's live XFEMM, switch-level inverter and stator thermal loop."""

import argparse
import csv
import hashlib
import json
import platform
import subprocess
import time
from dataclasses import asdict
from importlib.metadata import version
from itertools import groupby
from pathlib import Path

import numpy as np
from motulator.common.model import CarrierComparison
from p7_live_coupling import MotorState, advance
from p7_live_thermal import StatorThermalFE
from p7_live_xfemm import LiveXFEMM

from oeal.current_control import CurrentPIParameters, CurrentPIState, current_control_step
from oeal.foc import average_svpwm
from oeal.transforms import clarke, inverse_clarke, inverse_park, park


def record(path, row):
    exists = path.exists()
    with path.open("a", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(row))
        if not exists:
            writer.writeheader()
        writer.writerow(row)


def write_json(path, obj):
    path.write_text(json.dumps(obj, indent=2, allow_nan=False) + "\n", encoding="utf-8")


def switching_intervals(carrier, sample_period, duties, bus):
    durations, gates = carrier(sample_period, np.asarray(duties))
    if (not np.isfinite(durations).all() or np.any(durations < 0)
            or abs(sum(durations) - sample_period) > 1e-14):
        raise RuntimeError("carrier dwells do not close over the control period")
    pairs = ((float(h), tuple(int(g) for g in gate[0]))
             for h, gate in zip(durations, gates, strict=True) if h > 0)
    for upper, group in groupby(pairs, key=lambda pair: pair[1]):
        h = sum(duration for duration, _ in group)
        yield h, upper, np.asarray(clarke(*(bus * np.asarray(upper)))[:2])


def flux_tangent(sample, initial):
    delta = .2
    columns = []
    for direction in np.eye(2):
        state = MotorState(delta * direction, initial.theta_rad, initial.speed_rad_s,
                           sample(delta * direction, initial.theta_rad))
        columns.append((state.flux_ab_wb - initial.flux_ab_wb) / delta)
    tangent = np.column_stack(columns)
    symmetric = (tangent + tangent.T) / 2
    if (np.min(np.linalg.eigvalsh(symmetric)) <= 0
            or np.linalg.norm(tangent - tangent.T) / np.linalg.norm(tangent) > .01):
        raise RuntimeError("initial field flux tangent is not positive and reciprocal")
    return tangent


def switch_no_voltage_replay(state, replay, zero_voltage, voltage, dt, duration_end):
    return {
        "time_end_s": duration_end, "dwell_s": dt, "voltage_ab_v": voltage.tolist(),
        "initial_current_ab_a": state.current_ab_a.tolist(),
        "pwm_current_ab_a": replay.current_ab_a.tolist(),
        "zero_voltage_current_ab_a": zero_voltage.current_ab_a.tolist(),
        "pwm_flux_ab_wb": replay.flux_ab_wb.tolist(),
        "zero_voltage_flux_ab_wb": zero_voltage.flux_ab_wb.tolist(),
        "current_difference_a": float(np.linalg.norm(replay.current_ab_a
                                                     - zero_voltage.current_ab_a)),
        "flux_difference_wb": float(np.linalg.norm(replay.flux_ab_wb - zero_voltage.flux_ab_wb)),
    }


def simulate(args, case, directory):
    started = time.monotonic()
    ts = case["sample_period_s"]
    if not np.isfinite(ts) or ts <= 0:
        raise ValueError("the control period must be finite and positive")
    ticks, thermal_ticks = case["control_ticks"], case["thermal_ticks"]
    if (type(ticks) is not int or type(thermal_ticks) is not int or thermal_ticks <= 0
            or ticks <= 0 or ticks % thermal_ticks):
        raise ValueError("positive complete thermal windows are required")
    if not 0 < case["refined_field_mesh_mm"] < case["field_mesh_mm"] <= 1:
        raise ValueError("meshes must satisfy 0 < refined mesh < nominal mesh ≤ 1 mm")
    bus = case["dc_bus_v"]
    inertia, damping = case["rotor_inertia_kg_m2"], case["viscous_damping_nm_per_rad_s"]
    if not np.isfinite([inertia, damping]).all() or inertia <= 0 or damping < 0:
        raise ValueError("rotor inertia must be positive and damping nonnegative")
    delay = case["duty_delay_samples"]
    if type(delay) is not int or delay < 0:
        raise ValueError("delay must be a nonnegative number of control samples")
    field = LiveXFEMM(args.xfemm, directory / "solver", case["field_mesh_mm"])

    def sample(current_ab, theta):
        return field.solve(inverse_clarke(*current_ab), theta)

    initial_theta = case["initial_theta_mechanical_rad"]
    state = MotorState(np.zeros(2), initial_theta, case["initial_speed_rad_s"],
                       field.solve([0., 0., 0.], initial_theta, mesh=True))
    field.save_field(directory / "field-start")
    initial_nodes, initial_elements = state.field.nodes, state.field.elements
    thermal = StatorThermalFE(field.folder, ts * thermal_ticks, case["initial_stator_temp_c"],
                             case["ambient_c"])
    initial_resistance = thermal.resistance_ohm()
    temp_snapshots = [thermal.relative_temp_k + thermal.ambient_c]
    tangent = flux_tangent(sample, state)
    # Only the PI gains and nonlinear solver's preconditioner use the initial tangent.
    rotation = np.asarray([park(*axis, initial_theta) for axis in np.eye(2)]).T
    ld, lq = np.diag(rotation @ tangent @ rotation.T)
    bw = case["controller_bandwidth_rad_s"]
    pi = CurrentPIParameters(bw * ld, bw * initial_resistance, bw * lq,
                             bw * initial_resistance, bus / np.sqrt(3),
                             case["reference_current_limit_a"], bw)
    controller = CurrentPIState()
    carrier = CarrierComparison(delay=2 * delay, single_update=True, t_d=0)
    reference_schedule = dict(case["iq_schedule"])
    load_schedule = dict(case["load_schedule"])
    reference = load = 0.
    now = 0.
    energy = np.zeros(3)
    max_flux_error = max_speed_error = max_heat_error = max_phase_current = 0.
    max_ripple = 0.
    dwell_count = field_steps = active_dwells = 0
    replay = None
    measured_q = []
    torque_values = [state.field.torque_nm]

    def advance_with_voltage(previous, duration, voltage, resistance, load):
        return advance(
            previous, duration, voltage, resistance, load, inertia, damping, tangent, sample,
            flux_tolerance=case["flux_residual_tolerance_wb"],
            speed_tolerance=case["speed_residual_tolerance_rad_s"],
        )

    for tick in range(ticks):
        # Both sampled signals are latched for the control interval.
        resistance = thermal.resistance_ohm()
        reference = reference_schedule.get(tick, reference)
        load = load_schedule.get(tick, load)
        measured_d, measured_q_start = park(*state.current_ab_a, state.theta_rad)
        flux_d, flux_q = park(*state.flux_ab_wb, state.theta_rad)
        output = current_control_step(
            pi, controller, reference_d_a=0., reference_q_a=reference,
            measured_d_a=measured_d, measured_q_a=measured_q_start, period_s=ts,
            feedforward_d_v=-state.speed_rad_s * flux_q, feedforward_q_v=state.speed_rad_s * flux_d,
        )
        controller = output.next_state
        _, _, duties = average_svpwm(
            *inverse_park(output.vd_v, output.vq_v, state.theta_rad), bus)
        iq_within_period = [measured_q_start]

        for h, gates, voltage in switching_intervals(carrier, ts, duties, bus):
            dwell_count += 1
            energized = np.any(voltage)
            active_dwells += int(energized)
            dt = h / args.field_substeps
            for piece in range(args.field_substeps):
                before = state
                step = advance_with_voltage(before, dt, voltage, resistance, load)
                state = step.state
                max_flux_error = max(max_flux_error, step.flux_residual_wb)
                max_speed_error = max(max_speed_error, step.speed_residual_rad_s)
                if replay is None and energized:
                    zero = advance_with_voltage(
                        before, dt, np.zeros(2), resistance, load).state
                    replay = switch_no_voltage_replay(before, state, zero, voltage, dt, now + dt)
                    write_json(directory / "voltage-replay.json", replay)
                old_abc = before.field.current_abc_a
                new_abc = state.field.current_abc_a
                # Integrate the square of the linear within-step current interpolation.
                energy += dt * resistance * (old_abc**2 + old_abc * new_abc + new_abc**2) / 3
                ia, ib, ic = map(float, new_abc)
                max_phase_current = max(max_phase_current, abs(ia), abs(ib), abs(ic))
                flux_a, flux_b = state.flux_ab_wb
                id_end, iq_end = park(*state.current_ab_a, state.theta_rad)
                iq_within_period.append(iq_end)
                torque_values.append(state.field.torque_nm)
                record(directory / "switching.csv", {
                    "tick": tick, "dwell": dwell_count, "substep": piece, "start_s": now,
                    "end_s": now + dt, "dwell_s": dt, "gate_a": gates[0], "gate_b": gates[1],
                    "gate_c": gates[2], "v_alpha_v": voltage[0], "v_beta_v": voltage[1],
                    "i_a_a": ia, "i_b_a": ib, "i_c_a": ic, "id_a": id_end, "iq_a": iq_end,
                    "flux_alpha_wb": flux_a, "flux_beta_wb": flux_b,
                    "gap_bx_t": state.field.gap_b_t[0], "gap_by_t": state.field.gap_b_t[1],
                    "torque_nm": state.field.torque_nm, "theta_rad": state.theta_rad,
                    "speed_rad_s": state.speed_rad_s, "resistance_ohm": resistance,
                    "load_nm": load, "flux_residual_wb": step.flux_residual_wb,
                    "speed_residual_rad_s": step.speed_residual_rad_s,
                })
                field_steps += 1
                now += dt

        if abs(now - (tick + 1) * ts) > 1e-14:
            raise RuntimeError("global field clock diverged from the controller clock")
        measured_q.append(float(iq_within_period[-1]))
        ripple = float(max(iq_within_period) - min(iq_within_period))
        max_ripple = max(max_ripple, ripple)
        record(directory / "control.csv", {
            "tick": tick, "start_s": tick * ts, "end_s": now, "iq_reference_a": reference,
            "id_start_a": measured_d, "iq_start_a": measured_q_start, "iq_end_a": measured_q[-1],
            "iq_peak_to_peak_a": ripple, "vd_command_v": output.vd_v,
            "vq_command_v": output.vq_v, "duty_a": duties[0], "duty_b": duties[1],
            "duty_c": duties[2], "voltage_limited": int(output.voltage_limited),
            "resistance_ohm": resistance,
        })
        if (tick + 1) % thermal_ticks == 0:
            heat = thermal.step(energy)
            max_heat_error = max(max_heat_error, abs(heat["balance_j"]))
            temperatures = heat.pop("winding_temp_c")
            record(directory / "thermal.csv", {
                "time_s": now, "energy_a_j": energy[0], "energy_b_j": energy[1],
                "energy_c_j": energy[2], "temp_a_c": temperatures[0],
                "temp_b_c": temperatures[1], "temp_c_c": temperatures[2],
                **heat,
            })
            temp_snapshots.append(thermal.relative_temp_k + thermal.ambient_c)
            energy.fill(0)
        print(f"{tick + 1}/{ticks} samples, t={1e3 * now:.3f} ms, "
              f"iq={measured_q[-1]:+.4f} A, {field.attempts} field solves", flush=True)

    np.savez_compressed(directory / "thermal-fields.npz", xy_m=thermal.mesh.p.T,
                        triangles=thermal.mesh.t.T, copper=thermal.copper_elements,
                        time_s=np.arange(len(temp_snapshots)) * thermal_ticks * ts,
                        temperature_c=np.asarray(temp_snapshots))
    nominal = sample(state.current_ab_a, state.theta_rad)
    field.save_field(directory / "field-final")
    refined_driver = LiveXFEMM(args.xfemm, directory / "solver-refined",
                               case["refined_field_mesh_mm"])
    refined = refined_driver.solve(inverse_clarke(*state.current_ab_a), state.theta_rad)
    refined_driver.save_field(directory / "field-final-refined")
    flux_difference = float(np.linalg.norm(nominal.flux_abc_wb - refined.flux_abc_wb)
                            / np.linalg.norm(refined.flux_abc_wb))
    torque_difference = abs(nominal.torque_nm - refined.torque_nm)
    if replay is None:
        raise RuntimeError("no active voltage vector was produced")
    checks = {
        "live_voltage_changes_current": replay["current_difference_a"]
        >= case["voltage_replay_min_current_difference_a"],
        "live_voltage_changes_fe_flux": replay["flux_difference_wb"]
        >= case["voltage_replay_min_flux_difference_wb"],
        "q_current_reverses": max(measured_q) > case["reversal_min_sampled_iq_a"]
        and measured_q[-1] < -case["reversal_min_sampled_iq_a"],
        "torque_reverses": max(torque_values) > case["reversal_min_torque_nm"]
        and nominal.torque_nm < -case["reversal_min_torque_nm"],
        "thermal_resistance_used_by_circuit": initial_resistance != resistance,
        "refined_flux": flux_difference <= case["final_mesh_flux_relative_tolerance"],
        "refined_torque": torque_difference <= case["final_mesh_torque_absolute_tolerance_nm"],
    }
    checks = {name: bool(value) for name, value in checks.items()}
    summary = {
        "case": case["case"], "passed": all(checks.values()), "checks": checks,
        "duration_s": now, "control_ticks": ticks, "gate_dwells": dwell_count,
        "active_gate_dwells": active_dwells, "field_substeps_per_dwell": args.field_substeps,
        "coupled_field_steps": field_steps, "xfemm_solves_nominal": field.attempts,
        "xfemm_solves_refined": refined_driver.attempts, "thermal_steps": ticks // thermal_ticks,
        "nominal_mesh": {"nodes": initial_nodes, "elements": initial_elements},
        "refined_mesh": {"nodes": refined.nodes, "elements": refined.elements},
        "flux_tangent_ab_h": tangent.tolist(), "controller": asdict(pi),
        "max_flux_residual_wb": max_flux_error, "max_speed_residual_rad_s": max_speed_error,
        "max_thermal_balance_j": max_heat_error, "max_phase_current_a": max_phase_current,
        "max_intraperiod_iq_span_a": max_ripple, "min_sampled_iq_a": min(measured_q),
        "max_sampled_iq_a": max(measured_q), "final_iq_a": measured_q[-1],
        "max_torque_nm": max(torque_values), "min_torque_nm": min(torque_values),
        "final_torque_nm": nominal.torque_nm, "final_theta_rad": state.theta_rad,
        "final_speed_rad_s": float(state.speed_rad_s),
        "initial_resistance_ohm": initial_resistance, "last_resistance_used_ohm": resistance,
        "final_resistance_ohm": thermal.resistance_ohm(),
        "final_winding_temp_c": thermal.winding_temperatures().tolist(),
        "final_mesh_flux_relative_difference": flux_difference,
        "final_mesh_torque_absolute_difference_nm": torque_difference,
        "voltage_replay": replay, "wall_time_s": time.monotonic() - started,
    }
    write_json(directory / "summary.json", summary)
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--xfemm", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path, help="new audit directory")
    parser.add_argument("--protocol", type=Path,
                        default=Path(__file__).with_name("p7-live-field-loop.json"))
    parser.add_argument("--field-substeps", type=int, choices=(1, 2, 4), default=1)
    args = parser.parse_args()
    case = json.loads(args.protocol.read_text(encoding="utf-8"))
    args.output.mkdir(parents=True)
    write_json(args.output / "input.json", case)
    sources = [Path(__file__).with_name(name) for name in (
        "p7_live_field_loop.py", "p7_live_coupling.py", "p7_live_xfemm.py", "p7_live_thermal.py",
        "p7_slotless_model.py", "p7_femm_reference.py",
    )]
    repo = Path(__file__).resolve().parents[1]
    sources += [repo / "src/oeal" / name for name in (
        "current_control.py", "foc.py", "transforms.py",
    )]
    git = subprocess.run(["git", "rev-parse", "HEAD"], cwd=repo,
                         capture_output=True, text=True, check=False)
    dependencies = ("numpy", "scipy", "motulator", "scikit-fem")
    write_json(args.output / "provenance.json", {
        "oeal_head": git.stdout.strip() or None,
        "source_sha256": {str(path.resolve().relative_to(repo)): hashlib.sha256(
            path.read_bytes()).hexdigest() for path in sources},
        "xfemm_binary_sha256": hashlib.sha256(args.xfemm.read_bytes()).hexdigest(),
        "xfemm_source_commit_expected": case["xfemm_source_commit"],
        "python": platform.python_version(), "platform": platform.platform(),
        "dependencies": {name: version(name) for name in dependencies},
        "field_substeps": args.field_substeps,
        "command_arguments": {
            "xfemm": str(args.xfemm.resolve()), "protocol": str(args.protocol.resolve()),
            "output": str(args.output.resolve()),
        },
    })
    try:
        summary = simulate(args, case, args.output)
    except Exception as exc:
        write_json(args.output / "failure.json", {"passed": False, "error": str(exc)})
        raise
    print(f"{'PASS' if summary['passed'] else 'FAIL'} {args.output / 'summary.json'}")
    return 0 if summary["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())

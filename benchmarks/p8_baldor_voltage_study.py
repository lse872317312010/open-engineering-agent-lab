"""Audit voltage limiting and electrical-to-mechanical energy on guarded trajectories."""

import argparse
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
from p8_baldor_guarded_study import (
    drive_command,
    read_json,
    run_case,
    verify_measured_study,
    write_json,
)
from p8_fit_external import file_hash
from p8_run_external_drive import validate_fit
from scipy.integrate import trapezoid


def energy_balance(trajectory, voltage, resistance, relative_limit):
    t = trajectory["time_s"]
    current = trajectory["current_dq_a"]
    flux = trajectory["flux_dq_wb"]
    terminal_power = 1.5 * np.real(voltage * current.conj())
    copper_power = 1.5 * resistance * np.abs(current)**2
    mechanical_power = trajectory["torque_nm"] * trajectory["speed_rad_s"]
    magnetic_energy = 1.5 * np.sum(np.real((current[1:] + current[:-1]).conj()
                                           * np.diff(flux))) / 2
    amounts = {"input_j": float(trapezoid(terminal_power, t)),
               "resistive_j": float(trapezoid(copper_power, t)),
               "mechanical_conversion_j": float(trapezoid(mechanical_power, t)),
               "magnetic_field_change_j": float(magnetic_energy)}
    throughput = float(trapezoid(np.abs(terminal_power), t))
    residual = amounts["input_j"] - sum(val for name, val in amounts.items() if name != "input_j")
    relative = abs(residual) / throughput if throughput > 0 else None
    return {**amounts, "input_energy_throughput_j": throughput, "balance_residual_j": residual,
            "relative_balance_residual": relative,
            "passed": relative is not None and relative <= relative_limit}


def analyze(folder, config, protocol):
    evidence = read_json(folder / "summary.json")["voltage_trace"]
    voltage_path = folder / evidence["file"]
    if file_hash(voltage_path) != evidence["sha256"]:
        raise ValueError("voltage trace differs from drive evidence")
    with np.load(voltage_path, allow_pickle=False) as raw_voltage:
        voltage = dict(raw_voltage)
    with np.load(folder / "trajectory.npz", allow_pickle=False) as raw_trajectory:
        trajectory = dict(raw_trajectory)
    t = trajectory["time_s"]
    if not np.array_equal(t, voltage["plant_time_s"]):
        raise ValueError("applied voltage and trajectory must use the same time base")
    control_time = voltage["controller_time_s"]
    applied, bus = voltage["applied_line_voltage_span_v"], voltage["plant_dc_voltage_v"]
    np.testing.assert_allclose(bus, config["dc_voltage_v"], rtol=0, atol=0)
    utilization = applied / bus
    allowed_error = protocol["voltage_tolerance_v"]
    max_span_excess = max(0.0, float(np.max(applied - bus)))
    command = voltage["voltage_command_abs_v"]
    limited = voltage["voltage_limited_abs_v"]
    reduced = command - limited > allowed_error
    windows = []
    speed = trajectory["speed_rad_s"]
    for start, end in protocol["windows_s"]:
        plant_window = (t >= start) & (t <= end)
        ctrl_window = (control_time >= start) & (control_time <= end)
        if not plant_window.any() or not ctrl_window.any():
            raise ValueError("a frozen comparison window has no samples")
        windows.append({
            "window_s": [start, end],
            "speed_last_rad_s": float(speed[plant_window][-1]),
            "speed_mean_rad_s": float(np.mean(speed[plant_window])),
            "terminal_speed_error_rad_s": float(
                speed[plant_window][-1] - config["speed_reference_rad_s"]
            ),
            "max_line_span_fraction_of_bus": float(np.max(utilization[plant_window])),
            "voltage_magnitude_reduced_fraction": float(np.mean(reduced[ctrl_window])),
            "median_flux_reference_wb": float(np.median(voltage["flux_reference_wb"][ctrl_window])),
            "median_torque_reference_nm": float(
                np.median(voltage["torque_reference_nm"][ctrl_window])
            ),
            "controller_samples": int(ctrl_window.sum()),
        })
    energy = energy_balance(trajectory, voltage["applied_voltage_dq_v"], config["resistance_ohm"],
                            protocol["max_relative_power_balance_error"])
    return {"voltage_trace": evidence, "windows": windows, "energy_balance": energy,
            "whole_run_reduced_voltage_samples": int(reduced.sum()),
            "controller_samples": len(control_time), "max_line_span_excess_v": max_span_excess,
            "passed": max_span_excess <= allowed_error and energy["passed"]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--measured-run", type=Path, required=True)
    parser.add_argument("--guarded-protocol", type=Path, required=True)
    parser.add_argument("--protocol", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--jobs", type=int, default=3)
    args = parser.parse_args()
    if args.jobs < 1:
        parser.error("--jobs must be positive")
    protocol = read_json(args.protocol)
    guarded_digest = file_hash(args.guarded_protocol)
    if protocol["guarded_protocol_sha256"] != guarded_digest:
        raise ValueError("the guarded protocol differs from the frozen voltage study")
    guarded = read_json(args.guarded_protocol)
    verify_measured_study(args.measured_run, guarded)
    base = guarded["drive"]
    config = base | {key: protocol[key] for key in (
        "speed_reference_rad_s", "duration_s", "load_step_nm", "load_step_time_s",
    )} | {"current_limit_a": base["current_limit_a"] * guarded["reference_current_fraction"]}
    fit, _, poles = validate_fit(args.measured_run / "fit", config)
    commands = [*drive_command(args.measured_run), "--save-voltage-trace"]
    cases = [(f"{name}_{bus:g}v", config | settings | {"dc_voltage_v": bus})
             for name, settings in protocol["parameter_sets"].items()
             for bus in protocol["dc_bus_v"]]
    args.output.mkdir(parents=True)

    def evaluate(case):
        name, values = case
        run = run_case(args.output, name, values, commands, poles)
        diagnostic = None
        if run["status"] == "completed":
            diagnostic = analyze(args.output / name, values, protocol)
        return name, {"drive": run, "diagnostic": diagnostic}

    with ThreadPoolExecutor(max_workers=args.jobs) as pool:
        results = dict(pool.map(evaluate, cases))
    passed = all(case["diagnostic"] and case["diagnostic"]["passed"] for case in results.values())
    write_json(args.output / "summary.json", {"protocol_sha256": file_hash(args.protocol),
               "guarded_protocol_sha256": guarded_digest, "model_sha256": fit["model_sha256"],
               "cases": results, "passed": passed})
    if not passed:
        raise SystemExit("voltage replay did not meet the frozen numerical checks")


if __name__ == "__main__":
    main()

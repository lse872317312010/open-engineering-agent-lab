"""Replay balances from paired live field logs, then compare the controller sample endpoints."""

import argparse
import json
from pathlib import Path

import numpy as np

from oeal.transforms import clarke


def check_run(directory, *, require_acceptance=True):
    case = json.loads((directory / "input.json").read_text())
    summary = json.loads((directory / "summary.json").read_text())
    switch = np.genfromtxt(directory / "switching.csv", delimiter=",", names=True)
    control = np.genfromtxt(directory / "control.csv", delimiter=",", names=True)
    thermal = np.atleast_1d(np.genfromtxt(directory / "thermal.csv", delimiter=",", names=True))
    start_log = (directory / "field-start/last-solver.log").read_text().splitlines()
    initial_field = next(line for line in start_log if line.startswith("OEAL "))
    initial = np.fromstring(initial_field.removeprefix("OEAL "), sep=" ")
    initial[3:7] *= summary.get("native_integral_scale", 1.)
    current = np.array([switch["i_a_a"], switch["i_b_a"], switch["i_c_a"]])
    circuit_i = np.asarray([clarke(*abc)[:2] for abc in current.T])
    circuit_u = np.array([switch["v_alpha_v"], switch["v_beta_v"]]).T
    flux = np.array([switch["flux_alpha_wb"], switch["flux_beta_wb"]]).T
    old_current = np.vstack((np.zeros(2), circuit_i[:-1]))
    old_flux = np.vstack((clarke(*initial[3:6])[:2], flux[:-1]))
    dt = switch["dwell_s"]
    resistance = switch["resistance_ohm"]
    flux_error = flux - old_flux - dt[:, None] * (
        circuit_u - resistance[:, None] * (old_current + circuit_i) / 2)
    omega = switch["speed_rad_s"]
    prior_omega = np.r_[case["initial_speed_rad_s"], omega[:-1]]
    theta = switch["theta_rad"]
    prior_theta = np.r_[case["initial_theta_mechanical_rad"], theta[:-1]]
    position_error = theta - prior_theta - dt * (omega + prior_omega) / 2
    torque = switch["torque_nm"]
    prior_torque = np.r_[initial[6], torque[:-1]]
    speed_error = omega - prior_omega - dt / case["rotor_inertia_kg_m2"] * (
        (torque + prior_torque) / 2 - switch["load_nm"]
        - case["viscous_damping_nm_per_rad_s"] * (omega + prior_omega) / 2)
    old_abc = np.column_stack((np.zeros(3), current[:, :-1]))
    joule = dt * resistance * (old_abc**2 + old_abc * current + current**2) / 3
    tracked_energy = np.array([thermal["energy_a_j"], thermal["energy_b_j"],
                               thermal["energy_c_j"]])
    windows = switch["tick"] // case["thermal_ticks"]
    replayed_energy = np.column_stack(
        [joule[:, windows == n].sum(axis=1) for n in range(len(thermal))])
    # Detect any coordinate, indexing or scheduling mismatch between the independent logs.
    checks = {
        "run_passed": not require_acceptance or summary["passed"],
        "clocks_contiguous": np.max(np.abs(switch["start_s"] - np.r_[0, switch["end_s"][:-1]]))
        <= 1e-14 and abs(switch["end_s"][-1] - summary["duration_s"]) <= 1e-14,
        "three_wire_balance": np.max(np.abs(current.sum(axis=0))) <= 1e-12,
        "flux_balance": np.max(np.abs(flux_error)) <= case["flux_residual_tolerance_wb"],
        "position_balance": np.max(np.abs(position_error)) <= 1e-12,
        "mechanical_balance": np.max(np.abs(speed_error)) <= case["speed_residual_tolerance_rad_s"],
        "thermal_import": np.max(np.abs(replayed_energy - tracked_energy)) <= 1e-12,
        "thermal_balance": np.max(np.abs(thermal["copper_j"] - thermal["storage_increment_j"]
                                         - thermal["convection_j"])) <= 1e-8,
        "thermal_feedback_clock": np.array_equal(
            control["resistance_ohm"],
            np.repeat(np.r_[summary["initial_resistance_ohm"], thermal["resistance_ohm_next"][:-1]],
                      case["thermal_ticks"])),
    }
    if not all(checks.values()):
        raise ValueError(f"failed log replay in {directory}: {checks}")
    return case, summary, control, switch


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("nominal", type=Path)
    parser.add_argument("half_dwell", type=Path, nargs="?")
    args = parser.parse_args()
    case, nominal, control, _ = check_run(args.nominal)
    if args.half_dwell is None:
        print(json.dumps({"passed": True, "run_logs_verified": True}, indent=2))
        return 0
    case_half, half, control_half, _ = check_run(args.half_dwell)
    if (case != case_half or nominal["field_substeps_per_dwell"] != 1
            or half["field_substeps_per_dwell"] != 2 or not np.array_equal(
                control["start_s"], control_half["start_s"])):
        raise ValueError("use the same case with one versus two field steps per dwell")
    metrics = {
        "max_sampled_iq_difference_a": float(np.max(np.abs(control["iq_end_a"]
                                                            - control_half["iq_end_a"]))),
        "final_torque_difference_nm": abs(nominal["final_torque_nm"] - half["final_torque_nm"]),
    }
    thresholds = {"max_sampled_iq_difference_a": .03, "final_torque_difference_nm": .001}
    passed = all(metrics[key] <= tolerance for key, tolerance in thresholds.items())
    print(json.dumps({"passed": passed, "both_run_logs_verified": True, "metrics": metrics,
                      "thresholds": thresholds}, indent=2, allow_nan=False))
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())

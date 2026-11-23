"""Test simple fixed-speed identification biases against the Baldor FEM residual."""

import argparse
from pathlib import Path

import numpy as np
from p8_baldor_fem_affine_correction import rated_indices
from p8_baldor_guarded_study import read_json, verify_measured_study, write_json
from p8_fit_external import evaluate, file_hash, positive_number

RESISTANCE = "delta_resistance_ohm"
VOLTAGE_D = "delta_voltage_d_v"
VOLTAGE_Q = "delta_voltage_q_v"
CANDIDATES = {
    "original": (),
    "resistance_only": (RESISTANCE,),
    "voltage_offset_only": (VOLTAGE_D, VOLTAGE_Q),
    "resistance_and_voltage_offset": (RESISTANCE, VOLTAGE_D, VOLTAGE_Q),
}


def voltage_basis(current, candidate):
    """Return columns for j omega_e (psi_measured - psi_FEM) = delta_u - delta_R i."""
    columns = {RESISTANCE: -current, VOLTAGE_D: np.ones_like(current),
               VOLTAGE_Q: np.full_like(current, 1j)}
    return np.column_stack([columns[name] for name in CANDIDATES[candidate]])


def fit_bias(current, voltage_residual, candidate):
    basis = voltage_basis(current, candidate)
    system = np.concatenate((basis.real, basis.imag))
    target = np.concatenate((voltage_residual.real, voltage_residual.imag))
    coefficients, _, rank, _ = np.linalg.lstsq(system, target, rcond=None)
    if rank != basis.shape[1] or not np.isfinite(coefficients).all():
        raise ValueError(f"unidentifiable or nonfinite identification bias: {candidate}")
    return coefficients


def analyse(current, measured, fem, groups, omega_e, limits):
    train, holdout = groups["train"], groups["holdout"]
    voltage_residual = 1j * omega_e * (measured - fem)
    predictions = {"original": fem}
    results = {}
    for candidate, names in CANDIDATES.items():
        coefficients = np.empty(0)
        if names:
            coefficients = fit_bias(current[train], voltage_residual[train], candidate)
            delta_voltage = voltage_basis(current, candidate) @ coefficients
            predictions[candidate] = fem + delta_voltage / (1j * omega_e)
        scores = {role: evaluate(measured[idx], predictions[candidate][idx])
                  for role, idx in groups.items()}
        results[candidate] = {
            "train_coefficients": dict(zip(names, coefficients.tolist(), strict=True)),
            "error_wb": scores,
            "holdout_budget_checks": {key: scores["holdout"][key] <= value
                                      for key, value in limits.items()},
        }

    # Grant the full hypothesis free coefficients on the holdout itself to bound its RMSE.
    full = "resistance_and_voltage_offset"
    ideal = fit_bias(current[holdout], voltage_residual[holdout], full)
    closest = voltage_basis(current[holdout], full) @ ideal
    floor = evaluate(voltage_residual[holdout], closest)["rmse"] / omega_e
    return results, predictions, floor


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cross-run", type=Path, required=True)
    parser.add_argument("--cross-protocol", type=Path, required=True)
    parser.add_argument("--measured-run", type=Path, required=True)
    parser.add_argument("--protocol", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()

    protocol = read_json(args.protocol)
    if protocol["diagnostic_half_plane"] != "positive_q" or protocol["candidates"] != list(
        CANDIDATES
    ):
        raise ValueError("diagnostic half-plane or candidates differ from the frozen protocol")
    verify_measured_study(args.measured_run, protocol)
    snapshot_path = args.measured_run / "frozen-inputs.json"
    snapshot = read_json(snapshot_path)
    cross_path = args.cross_run / "summary.json"
    cross = read_json(cross_path)
    cross_digest = file_hash(args.cross_protocol)
    source = read_json(args.cross_protocol)
    points_file = args.cross_run / "point-results.npz"
    points_digest = file_hash(points_file)
    if (cross_digest != protocol["cross_source_protocol_sha256"]
            or cross_digest != cross["protocol_sha256"]
            or points_digest != protocol["cross_point_results_sha256"]
            or points_digest != cross["point_results_sha256"]
            or cross["input_sha256"]["measurement"] != snapshot["source_npz_sha256"]):
        raise ValueError("cross-source inputs differ from the frozen FEM comparison")
    with np.load(points_file, allow_pickle=False) as data:
        current = data["current_dq_a"]
        measured, fem = data["measured_flux_dq_wb"], data["fem_mean_flux_dq_wb"]
        rated = data["rated_mask"]

    rated_groups = rated_indices(
        args.measured_run, current, measured, rated, protocol["point_counts"]
    )
    # The published negative-q mirror points do not give independent rows for this fit.
    groups = {role: idx[current[idx].imag > 0] for role, idx in rated_groups.items()}
    speed = positive_number(protocol, "nominal_speed_rpm")
    pole_pairs = positive_number(protocol, "pole_pairs")
    if pole_pairs != source["nominal"]["pole_pairs"]:
        raise ValueError("pole pairs differ from the frozen motor specification")
    omega_e = 2 * np.pi * speed * pole_pairs / 60
    phase_resistance = positive_number(protocol, "vendor_line_to_line_resistance_ohm") / 2
    fit = read_json(args.measured_run / "fit/summary.json")
    base = positive_number(fit, "base_flux_wb")
    if base != cross["base_flux_wb"]:
        raise ValueError("cross-source and measured-fit flux bases differ")
    limits = {"rmse": base * source["screening"]["max_flux_rmse_pu"],
              "max": base * source["screening"]["max_flux_error_pu"]}
    results, predictions, floor = analyse(current, measured, fem, groups, omega_e, limits)

    args.output.mkdir(parents=True)
    indices = np.concatenate(list(groups.values()))
    data_file = args.output / "predictions.npz"
    np.savez_compressed(
        data_file, current_dq_a=current[indices], measured_flux_dq_wb=measured[indices],
        split=np.concatenate([np.repeat(role, len(idx)) for role, idx in groups.items()]),
        **{name: flux[indices] for name, flux in predictions.items()},
    )
    write_json(args.output / "summary.json", {
        "protocol_sha256": file_hash(args.protocol),
        "cross_source_summary_sha256": file_hash(cross_path),
        "cross_source_points_sha256": points_digest,
        "measured_snapshot_sha256": file_hash(snapshot_path),
        "predictions_sha256": file_hash(data_file),
        "diagnostic_half_plane": protocol["diagnostic_half_plane"],
        "split_points": {role: len(idx) for role, idx in groups.items()},
        "nominal_speed_rpm": speed,
        "nominal_electrical_speed_rad_s": omega_e,
        "vendor_phase_resistance_scale_ohm": phase_resistance,
        "flux_budgets_wb": limits,
        "models": results,
        "best_possible_holdout_rmse_wb": floor,
        "holdout_rmse_budget_possible_for_tested_class": floor <= limits["rmse"],
    })
    print(f"Best possible holdout RMSE for the tested class: {floor:.6f} Wb "
          f"(budget {limits['rmse']:.6f} Wb)")


if __name__ == "__main__":
    main()

"""Fit low-order FEM flux corrections only on the frozen Baldor training points."""

import argparse
from pathlib import Path

import numpy as np
from p8_baldor_cross_source import save_error_plot
from p8_baldor_guarded_study import read_json, verify_measured_study, write_json
from p8_fit_external import evaluate, file_hash, load_points, positive_number

COEFFICIENTS = {
    "original": (),
    "pm_offset": ("pm_offset_wb",),
    "isotropic_inductance": ("pm_offset_wb", "common_inductance_h"),
    "axis_inductance": ("pm_offset_wb", "d_inductance_h", "q_inductance_h"),
}


def design(current, kind):
    columns = {"pm_offset_wb": np.ones_like(current), "common_inductance_h": current,
               "d_inductance_h": current.real, "q_inductance_h": 1j * current.imag}
    names = COEFFICIENTS[kind]
    if not names:
        return np.empty((len(current), 0))
    return np.column_stack([columns[name] for name in names])


def fit_correction(kind, current, residual):
    basis = design(current, kind)
    real_system = np.concatenate((basis.real, basis.imag))
    target = np.concatenate((residual.real, residual.imag))
    coefficients, _, rank, _ = np.linalg.lstsq(real_system, target, rcond=None)
    if rank != basis.shape[1] or not np.isfinite(coefficients).all():
        raise ValueError(f"unidentifiable or nonfinite correction: {kind}")
    return coefficients


def rated_indices(measured, current, flux, rated, counts):
    groups = {}
    lookup = {i: idx for idx, i in enumerate(current)}
    if len(lookup) != len(current):
        raise ValueError("cross-source current coordinates must be unique")
    for role, expected in counts.items():
        i, psi = load_points(measured / f"splits/{role}.npz")
        indices = np.array([lookup[value] for value in i])
        if not np.array_equal(flux[indices], psi):
            raise ValueError(f"electrical measurements differ between source studies: {role}")
        groups[role] = indices[rated[indices]]
        if len(groups[role]) != expected:
            raise ValueError(f"rated counts differ from the frozen correction protocol: {role}")
    combined = np.concatenate(list(groups.values()))
    if not np.array_equal(np.sort(combined), np.flatnonzero(rated)):
        raise ValueError("each rated point must belong to exactly one frozen group")
    return groups


def audit_inductance(map_forward, radius, step, selected):
    axis = np.arange(-int(radius / step), int(radius / step) + 1) * step
    grid = (axis[:, None] + 1j * axis).ravel()
    grid = grid[np.abs(grid) <= radius]
    jac = map_forward.jacobian(grid)
    offsets = selected["coefficients"]
    common = offsets.get("common_inductance_h", 0.0)
    corrected = jac + np.diag([common + offsets.get("d_inductance_h", 0.0),
                               common + offsets.get("q_inductance_h", 0.0)])
    return {"points": len(grid),
            "original_minimum_eigenvalue_h": float(np.linalg.eigvalsh(jac).min()),
            "corrected_minimum_eigenvalue_h": float(np.linalg.eigvalsh(corrected).min()),
            "corrected_maximum_reciprocity_error_h": float(
                np.max(np.abs(corrected[:, 1, 0] - corrected[:, 0, 1]))
            )}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--upstream-root", type=Path, required=True)
    parser.add_argument("--cross-run", type=Path, required=True)
    parser.add_argument("--cross-protocol", type=Path, required=True)
    parser.add_argument("--measured-run", type=Path, required=True)
    parser.add_argument("--protocol", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()

    protocol = read_json(args.protocol)
    verify_measured_study(args.measured_run, protocol)
    cross_digest = file_hash(args.cross_protocol)
    cross = read_json(args.cross_run / "summary.json")
    source = read_json(args.cross_protocol)
    points_file = args.cross_run / "point-results.npz"
    snapshot = read_json(args.measured_run / "frozen-inputs.json")
    if (cross_digest != protocol["cross_source_protocol_sha256"]
            or cross["protocol_sha256"] != cross_digest
            or cross["input_sha256"]["measurement"] != snapshot["source_npz_sha256"]
            or file_hash(points_file) != cross["point_results_sha256"]):
        raise ValueError("the original FEM and measurement evidence differs from the frozen study")
    entry = source["files"]["flux_map"]
    map_path = args.upstream_root / entry["path"]
    map_digest = file_hash(map_path)
    if map_digest != entry["sha256"] or map_digest != cross["input_sha256"]["flux_map"]:
        raise ValueError("the FEM map differs from the original comparison")
    with np.load(points_file, allow_pickle=False) as data:
        current, measured = data["current_dq_a"], data["measured_flux_dq_wb"]
        fem, rated = data["gradnet_flux_dq_wb"], data["rated_mask"]

    groups = rated_indices(args.measured_run, current, measured, rated, protocol["point_counts"])
    candidates = protocol["candidates_by_increasing_complexity"]
    if candidates != list(COEFFICIENTS):
        raise ValueError("the candidate order differs from the declared correction models")
    train, validation, holdout = (groups[role] for role in ("train", "validation", "holdout"))
    fits = {}
    for kind in candidates:
        beta = fit_correction(kind, current[train], (measured[train] - fem[train]))
        predicted = fem[validation] + design(current[validation], kind) @ beta
        fits[kind] = {"coefficients": dict(zip(COEFFICIENTS[kind], beta.tolist(), strict=True)),
                      "validation_error_wb": evaluate(measured[validation], predicted)}
    selected = min(candidates, key=lambda kind: fits[kind]["validation_error_wb"]["rmse"])
    args.output.mkdir(parents=True)
    choice = args.output / "selection.json"
    write_json(choice, {"protocol_sha256": file_hash(args.protocol), "selected": selected,
                        "candidates": fits, "cross_points_sha256": file_hash(points_file)})

    holdout_file = args.measured_run / "holdout/holdout-predictions.npz"
    evidence = read_json(args.measured_run / "holdout/summary.json")
    if file_hash(holdout_file) != evidence["predictions_sha256"]:
        raise ValueError("measured-map predictions differ from their evidence")
    with np.load(holdout_file, allow_pickle=False) as data:
        if (not np.array_equal(data["current_dq"], current[holdout])
                or not np.array_equal(data["flux_dq"], measured[holdout])):
            raise ValueError("measured-map scores must use identical ordered holdout points")
        comparison = {"original_fem": fem[holdout],
                      "measured_gradnet": data["predicted_flux_dq"],
                      "measured_linear": data["linear_flux_dq"]}
    beta = np.array(list(fits[selected]["coefficients"].values()))
    comparison["corrected_fem"] = fem[holdout] + design(current[holdout], selected) @ beta
    metrics = {name: evaluate(measured[holdout], prediction)
               for name, prediction in comparison.items()}
    base = cross["base_flux_wb"]
    limits = {"rmse": protocol["max_flux_rmse_pu"] * base,
              "max": protocol["max_flux_error_pu"] * base}
    checks = {metric: metrics["corrected_fem"][metric] <= limit for metric, limit in limits.items()}

    import motulator.drive.gradnet as gn

    map_forward = gn.FluxMap(gn.load_gradnet(map_path))
    radius = cross["rated_current_limit_a"]
    step = positive_number(protocol, "rated_jacobian_grid_step_a")
    inductance = audit_inductance(map_forward, radius, step, fits[selected])
    data_file = args.output / "holdout-correction.npz"
    np.savez_compressed(
        data_file, current_dq_a=current[holdout], measured_flux_wb=measured[holdout], **comparison,
    )
    labels = {"original_fem": "Original FEM", "corrected_fem": "Corrected FEM",
              "measured_gradnet": "Measured GradNet"}
    plot = [(label, np.abs(comparison[key] - measured[holdout])) for key, label in labels.items()]
    save_error_plot(args.output / "holdout-correction.png", current[holdout], plot, radius)
    write_json(args.output / "summary.json", {
        "selection_sha256": file_hash(choice), "selected": selected,
        "coefficients": fits[selected]["coefficients"], "points": len(holdout),
        "metrics_wb": metrics, "limits_wb": limits, "corrected_flux_checks": checks,
        "incremental_inductance": inductance, "arrays_sha256": file_hash(data_file),
    })
    print(f"Selected {selected}; corrected FEM holdout metrics {metrics['corrected_fem']}")


if __name__ == "__main__":
    main()

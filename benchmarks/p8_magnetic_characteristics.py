"""Screen measured magnetic characteristics inside the frozen training geometry."""

import argparse
import math
from importlib.metadata import version
from pathlib import Path

import numpy as np
from guarded_magnetic_map import GuardedMagneticMap, MagneticDomainError
from p8_baldor_guarded_study import read_json, verify_measured_study, write_json
from p8_fit_external import file_hash, load_points
from p8_run_external_drive import bounds, dq_domain, load_training_domain, positive, validate_fit


def residual_metrics(values):
    values = np.abs(values)
    return {"points": int(len(values)),
            "rmse": float(np.sqrt(np.mean(values**2))) if values.size else None,
            "max": float(values.max()) if values.size else None}


def rated_current_grid(radius, step, domain):
    span = int(radius / step)
    axis = step * np.arange(-span, span + 1)
    candidate = (axis[:, None] + 1j * axis).ravel()
    return candidate[domain(candidate)]


def check_jacobian(grid, analytic, forward, domain, steps):
    results = []
    for step in steps:
        probes = grid[:, None] + step * np.array([1, -1, 1j, -1j])
        mask = domain(probes).all(axis=1)
        flux = forward(probes[mask])
        derivative_d = (flux[:, 0] - flux[:, 1]) / (2 * step)
        derivative_q = (flux[:, 2] - flux[:, 3]) / (2 * step)
        numeric = np.stack((np.column_stack((derivative_d.real, derivative_q.real)),
                            np.column_stack((derivative_d.imag, derivative_q.imag))), axis=1)
        error = np.abs(numeric - analytic[mask])
        results.append({"step_a": step, "points": int(mask.sum()),
                        "max_component_difference_h": float(error.max()) if error.size else None})
    return results


def analyze_round_trips(grid, flux, train, forward, inverse, current_domain, flux_domain, radius):
    flux_supported = flux_domain(flux)
    from_flux = np.full(grid.shape, complex(np.nan, np.nan))
    from_flux[flux_supported] = inverse(flux[flux_supported])
    inverse_in_current_domain = flux_supported & current_domain(from_flux)

    train_current, train_flux = train
    train_in_scope = (np.abs(train_current) <= radius) & flux_domain(train_flux)
    flux_input = train_flux[train_in_scope]
    inverted = inverse(flux_input)
    current_supported = current_domain(inverted)
    from_current = forward(inverted[current_supported])
    return {
        "flux_in_training_domain": flux_supported, "current_after_round_trip_a": from_flux,
        "current_after_round_trip_in_domain": inverse_in_current_domain,
        "measured_flux_for_inverse_wb": flux_input, "inverse_current_a": inverted,
        "inverse_current_in_domain": current_supported, "reconstructed_flux_wb": from_current,
    }, {
        "rated_grid_current_round_trip_a": residual_metrics(
            from_flux[flux_supported] - grid[flux_supported]
        ),
        "rated_training_flux_round_trip_wb": residual_metrics(
            from_current - flux_input[current_supported]
        ),
        "rated_training_flux_points": int(len(flux_input)),
        "rated_grid_current_leaving_domain_after_round_trip": int(
            np.count_nonzero(flux_supported & ~inverse_in_current_domain)
        ),
    }


def sampled_voltage_envelope(grid, flux, torque, supported, pole_pairs, cfg, speeds):
    limit = cfg["dc_voltage_v"] / math.sqrt(3)
    results = []
    for speed in speeds:
        voltage = cfg["resistance_ohm"] * grid + 1j * pole_pairs * speed * flux
        admitted = np.flatnonzero(supported & (np.abs(voltage) <= limit))
        record = {"speed_rad_s": speed, "covered_feasible_points": int(len(admitted))}
        if admitted.size:
            best = int(admitted[np.argmax(torque[admitted])])
            record.update(max_sampled_torque_nm=float(torque[best]),
                          current_dq_a=[float(grid[best].real), float(grid[best].imag)],
                          voltage_v=float(abs(voltage[best])))
        else:
            record["max_sampled_torque_nm"] = None
        results.append(record)
    return {"voltage_limit_v": limit, "speeds": results}


def audit_mtpv_initial_brackets(par, magnitudes, inverse, current_domain, flux_domain):
    """Check the fixed endpoints required by motulator 0.25 before any root iteration."""
    angles = (0, 0.5 * np.pi) if par.psi_f == 0 else (0.5 * np.pi, np.pi)
    flux = magnitudes[:, None] * np.exp(1j * np.asarray(angles))
    input_supported = flux_domain(flux)
    current = np.full(flux.shape, complex(np.nan, np.nan))
    if input_supported.any():
        current[input_supported] = inverse(flux[input_supported])
    current_supported = current_domain(current)
    per_angle = []
    for column, angle in enumerate(angles):
        sampled = input_supported[:, column]
        maximum = float(np.max(np.abs(current[sampled, column]))) if sampled.any() else None
        per_angle.append({
            "angle_rad": angle, "flux_supported": int(sampled.sum()),
            "both_flux_and_current_supported": int(current_supported[:, column].sum()),
            "maximum_current_on_supported_flux_a": maximum,
        })
    return {"magnitude_count": len(magnitudes), "endpoints": per_angle,
            "pairs_with_both_endpoints_supported": int(current_supported.all(axis=1).sum())}


def audit_current_indexed_mtpv(loci, forward, flux_domain, magnitudes, pole_pairs):
    """Exercise the upstream positive-current solver through the forward-map guard."""
    angles = (0, 0.5 * np.pi) if loci.par.psi_f == 0 else (0.5 * np.pi, np.pi)
    endpoints = magnitudes[:, None] * np.exp(1j * np.asarray(angles))
    bracket_supported = forward.domain(endpoints).all(axis=1)
    results = []
    for magnitude, supported in zip(magnitudes, bracket_supported, strict=True):
        row = {"current_magnitude_a": float(magnitude),
               "both_bracket_endpoints_supported": bool(supported)}
        try:
            current = loci.compute_mtpv_current(float(magnitude))
            flux = forward(current) if np.isfinite(current) else None
        except MagneticDomainError:
            row["status"] = "domain_rejection"
        else:
            row["status"] = "no_bracketed_root"
            if flux is not None:
                row.update(
                    status="computed", current_dq_a=[float(current.real), float(current.imag)],
                    flux_dq_wb=[float(flux.real), float(flux.imag)],
                    flux_in_inverse_domain=bool(flux_domain(flux)),
                    torque_nm=float(1.5 * pole_pairs * np.imag(current * flux.conjugate())),
                )
        results.append(row)
    return results


def compute_loci(loci, forward, inverse, flux, flux_domain, radius, pole_pairs, cfg):
    mtpa = loci.compute_mtpa_locus(radius, num=cfg["mtpa_samples"])
    angles = np.linspace(0, 2 * np.pi, cfg["mtpa_check_angle_samples"])
    scan = np.abs(mtpa.i_s_dq)[:, None] * np.exp(1j * angles)
    scan_torque = 1.5 * pole_pairs * np.imag(scan * forward(scan).conj())
    sampled_best = np.max(scan_torque, axis=1)
    supported_flux = np.abs(flux[flux_domain(flux)])
    count = cfg["mtpv_samples"]
    probes = (np.linspace(supported_flux.min(), supported_flux.max(), count)
              if supported_flux.size else np.empty(0))
    mtpv_status = []
    for magnitude in probes:
        try:
            angle, current = loci.compute_mtpv_flux_angle(float(magnitude))
        except MagneticDomainError:
            mtpv_status.append({"flux_magnitude_wb": float(magnitude),
                                "status": "domain_rejection"})
            continue
        record = {"flux_magnitude_wb": float(magnitude), "status": "no_root"}
        if np.isfinite(angle) and np.isfinite(current):
            record.update(status="computed", angle_rad=float(angle),
                          current_dq_a=[float(current.real), float(current.imag)])
        mtpv_status.append(record)
    stats = {
        "mtpa_points": len(mtpa.i_s_dq),
        "mtpa_flux_in_inverse_domain": int(np.count_nonzero(flux_domain(mtpa.psi_s_dq))),
        "mtpa_peak_torque_nm": float(np.max(mtpa.tau_M)),
        "max_absolute_difference_from_sampled_mtpa_torque_nm": float(
            np.max(np.abs(mtpa.tau_M - sampled_best))
        ),
        "mtpv_probes": mtpv_status, "mtpv_first_inverse_rejection": inverse.first_rejection,
        "mtpv_first_forward_rejection": forward.first_rejection,
        "mtpv_initial_brackets": audit_mtpv_initial_brackets(
            loci.par, probes, inverse, forward.domain, flux_domain,
        ),
        "mtpv_current_indexed_probes": audit_current_indexed_mtpv(
            loci, forward, flux_domain, np.linspace(0, radius, count + 1)[1:], pole_pairs,
        ),
    }
    return mtpa, sampled_best, stats


def save_plots(output, grid, flux, torque, jac, mtpa, envelope):
    import matplotlib.pyplot as plt

    fields = ((flux.real, "d flux (Wb)"), (flux.imag, "q flux (Wb)"), (torque, "Torque (Nm)"),
              (jac[:, 0, 0] * 1e3, "Ldd (mH)"), (jac[:, 1, 1] * 1e3, "Lqq (mH)"),
              (jac[:, 0, 1] * 1e3, "Ldq (mH)"))
    fig, axes = plt.subplots(2, 3, figsize=(12, 7), layout="constrained")
    for ax, (field, label) in zip(axes.flat, fields, strict=True):
        dots = ax.scatter(grid.real, grid.imag, c=field, s=8, cmap="viridis")
        ax.set(xlabel="d current (A peak)", ylabel="q current (A peak)", aspect="equal")
        fig.colorbar(dots, ax=ax, label=label)
    fig.savefig(output / "rated-maps.png", dpi=160)
    plt.close(fig)
    panels = 2 if envelope is not None else 1
    fig, axes = plt.subplots(
        1, panels, figsize=(4.5 * panels, 4), layout="constrained", squeeze=False,
    )
    axes = axes[0]
    axes[0].plot(mtpa.i_s_dq.real, mtpa.i_s_dq.imag, marker=".")
    axes[0].set(xlabel="d current (A peak)", ylabel="q current (A peak)", title="MTPA")
    if envelope is not None:
        records = envelope["speeds"]
        axes[1].plot([r["speed_rad_s"] for r in records],
                     [r["max_sampled_torque_nm"] for r in records], marker=".")
        axes[1].set(xlabel="Mechanical speed (rad/s)", ylabel="Sampled torque (Nm)",
                    title="Voltage-constrained samples")
    fig.savefig(output / "model-loci.png", dpi=160)
    plt.close(fig)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--measured-run", type=Path, required=True)
    parser.add_argument("--protocol", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    source = args.measured_run
    protocol = read_json(args.protocol)
    verify_measured_study(source, protocol)
    cfg, screening = protocol["drive"], protocol["map_screening"]
    fit, paths, pole_pairs = validate_fit(source / "fit", cfg)
    training = source / "splits/train.npz"
    current_hull, flux_hull, _ = load_training_domain(training, fit)
    radius = positive(cfg, "current_domain_radius_a")
    current_domain = dq_domain(bounds(cfg, "current_domain_a"), current_hull, radius)
    flux_domain = dq_domain(bounds(cfg, "flux_domain_wb"), flux_hull)

    import motulator.drive.gradnet as gn
    from motulator.drive import model, utils

    forward = GuardedMagneticMap(gn.FluxMap(gn.load_gradnet(paths["flux"])), current_domain)
    inverse = GuardedMagneticMap(gn.CurrentMap(gn.load_gradnet(paths["current"])), flux_domain)
    step = positive(screening, "grid_step_a")
    grid = rated_current_grid(radius, step, current_domain)
    flux = forward(grid)
    jac = forward.jacobian(grid)
    symmetry = np.max(np.abs(jac[:, 0, 1] - jac[:, 1, 0]))
    eigen_min = np.min(np.linalg.eigvalsh(0.5 * (jac + jac.swapaxes(-2, -1))))
    differences = check_jacobian(
        grid, jac, forward, current_domain, screening["centered_difference_steps_a"]
    )
    round_trip, errors = analyze_round_trips(
        grid, flux, load_points(training), forward, inverse, current_domain, flux_domain, radius,
    )
    torque = 1.5 * pole_pairs * np.imag(grid * flux.conj())
    speeds = screening.get("sampled_mechanical_speed_rad_s")
    envelope = None
    if speeds is not None:
        envelope = sampled_voltage_envelope(
            grid, flux, torque, round_trip["flux_in_training_domain"], pole_pairs, cfg, speeds,
        )
    # The upstream magnetic loci only use the maps, derivatives and pole count.
    # Zero here is an unused placeholder when no resistance-dependent study is requested.
    par = model.SaturatedSynchronousMachinePars(
        n_p=pole_pairs, R_s=cfg.get("resistance_ohm", 0.0), psi_s_dq_fcn=forward
    )
    par.i_s_dq_fcn = inverse
    mtpa, sampled_best, loci = compute_loci(
        utils.ControlLoci(par), forward, inverse, flux, flux_domain, radius, pole_pairs, screening,
    )
    args.output.mkdir(parents=True)
    points = args.output / "characteristics.npz"
    np.savez_compressed(
        points, grid_current_dq_a=grid, grid_flux_dq_wb=flux, grid_torque_nm=torque,
        incremental_inductance_h=jac, mtpa_current_dq_a=mtpa.i_s_dq,
        mtpa_flux_dq_wb=mtpa.psi_s_dq, mtpa_torque_nm=mtpa.tau_M,
        mtpa_sampled_best_torque_nm=sampled_best, **round_trip,
    )
    save_plots(args.output, grid, flux, torque, jac, mtpa, envelope)
    report = {
        "protocol_sha256": file_hash(args.protocol), "training_sha256": file_hash(training),
        "model_sha256": fit["model_sha256"], "arrays_sha256": file_hash(points),
        "versions": {name: version(name) for name in ("motulator", "numpy", "scipy")},
        "rated_grid_points": len(grid), "rated_grid_with_flux_support": int(
            np.count_nonzero(round_trip["flux_in_training_domain"])
        ),
        "round_trip": errors, "incremental_inductance": {
            "max_reciprocity_difference_h": float(symmetry),
            "minimum_eigenvalue_h": float(eigen_min),
            "centered_differences": differences,
        },
        "loci": loci, "voltage_envelope": envelope,
        "scope": ("sampled properties of the fitted maps" if envelope is None else
                  "sampled properties of the fitted maps under ideal averaged voltage constraints"),
    }
    write_json(args.output / "summary.json", report)
    print(f"Evaluated {len(grid)} rated-current points and {loci['mtpa_points']} MTPA points")


if __name__ == "__main__":
    main()

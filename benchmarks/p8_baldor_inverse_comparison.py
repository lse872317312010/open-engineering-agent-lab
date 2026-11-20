"""Compare the fitted current map with motulator's guarded forward-map inversion."""

import argparse
from collections import Counter
from importlib.metadata import version
from pathlib import Path

import numpy as np
from guarded_magnetic_map import GuardedMagneticMap, MagneticDomainError
from p8_baldor_guarded_study import read_json, verify_measured_study, write_json
from p8_baldor_magnetic_characteristics import residual_metrics
from p8_fit_external import file_hash, load_points
from p8_run_external_drive import bounds, dq_domain, load_training_domain, positive, validate_fit


def compare_group(par, map_forward, inverse, current_domain, flux_domain, current, flux, limit):
    supported = flux_domain(flux)
    missing = complex(np.nan, np.nan)
    fitted = np.full(current.shape, missing)
    iterated = np.full(current.shape, missing)
    fitted_residual = np.full(current.shape, np.nan)
    iterated_residual = np.full(current.shape, np.nan)
    status = np.full(current.shape, "unsupported_flux", dtype="U24")
    accepted_probes = np.zeros(current.shape, dtype=int)
    jacobian_probes = np.zeros(current.shape, dtype=int)
    first_rejection = np.full(current.shape, missing)
    fitted[supported] = inverse(flux[supported])
    fitted_in_domain = supported & current_domain(fitted)
    fitted_residual[fitted_in_domain] = np.abs(
        par.psi_s_dq_fcn(fitted[fitted_in_domain]) - flux[fitted_in_domain]
    )
    original_forward = par.psi_s_dq_fcn
    for idx in np.flatnonzero(supported):
        guard = GuardedMagneticMap(map_forward, current_domain)
        par.psi_s_dq_fcn = guard
        try:
            candidate = par.iterate_i_s_dq(complex(flux[idx]))
        except MagneticDomainError:
            status[idx] = "domain_rejection"
            if "dq" in guard.first_rejection:
                first_rejection[idx] = complex(*guard.first_rejection["dq"])
        except ValueError as exc:
            if "not invertible" not in str(exc):
                raise
            status[idx] = "solver_rejection"
        else:
            iterated[idx] = candidate
            status[idx] = "returned_outside_domain"
            if current_domain(candidate):
                residual = abs(original_forward(candidate) - flux[idx])
                iterated_residual[idx] = residual
                status[idx] = "completed" if residual <= limit else "residual_exceeded"
        finally:
            par.psi_s_dq_fcn = original_forward
        accepted_probes[idx] = guard.evaluations
        jacobian_probes[idx] = guard.jacobian_evaluations

    common = status == "completed"
    arrays = {
        "input_current_a": current, "input_flux_wb": flux,
        "fitted_current_a": fitted, "fitted_current_in_domain": fitted_in_domain,
        "fitted_flux_residual_wb": fitted_residual, "iterated_current_a": iterated,
        "iterated_flux_residual_wb": iterated_residual, "iterated_status": status,
        "iterated_forward_evaluations": accepted_probes,
        "iterated_jacobian_evaluations": jacobian_probes,
        "iterated_first_rejected_current_a": first_rejection,
    }
    summary = {
        "input_points": len(current), "flux_supported_points": int(supported.sum()),
        "iterated_outcomes": dict(Counter(status.tolist())),
        "fitted_returned_outside_current_domain": int(
            np.count_nonzero(supported & ~fitted_in_domain)
        ),
        "fitted_current_error_all_supported_a": residual_metrics(
            fitted[supported] - current[supported]
        ),
        "fitted_current_error_common_a": residual_metrics(fitted[common] - current[common]),
        "iterated_current_error_common_a": residual_metrics(iterated[common] - current[common]),
        "fitted_forward_substitution_wb": residual_metrics(fitted_residual[fitted_in_domain]),
        "iterated_forward_substitution_success_wb": residual_metrics(iterated_residual[common]),
    }
    return arrays, summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--measured-run", type=Path, required=True)
    parser.add_argument("--characteristics-run", type=Path, required=True)
    parser.add_argument("--guarded-protocol", type=Path, required=True)
    parser.add_argument("--protocol", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()

    protocol = read_json(args.protocol)
    guarded_digest = file_hash(args.guarded_protocol)
    if protocol["guarded_protocol_sha256"] != guarded_digest:
        raise ValueError("the guarded protocol differs from the frozen comparison input")
    guarded = read_json(args.guarded_protocol)
    root = args.measured_run
    verify_measured_study(root, guarded)
    cfg = guarded["drive"]
    fit, paths, pole_pairs = validate_fit(root / "fit", cfg)
    training = root / "splits/train.npz"
    current_hull, flux_hull, _ = load_training_domain(training, fit)
    training_digest = file_hash(training)
    radius = positive(cfg, "current_domain_radius_a")
    current_domain = dq_domain(bounds(cfg, "current_domain_a"), current_hull, radius)
    flux_domain = dq_domain(bounds(cfg, "flux_domain_wb"), flux_hull)

    characteristics = args.characteristics_run / "characteristics.npz"
    source = read_json(args.characteristics_run / "summary.json")
    characteristics_digest = file_hash(characteristics)
    if (source["protocol_sha256"] != guarded_digest or source["training_sha256"] != training_digest
            or source["model_sha256"] != fit["model_sha256"]
            or source["arrays_sha256"] != characteristics_digest):
        raise ValueError("the characteristics output does not match the frozen analysis inputs")
    with np.load(characteristics, allow_pickle=False) as data:
        groups = {"rated_model_grid": (data["grid_current_dq_a"], data["grid_flux_dq_wb"])}
    for name, split in (("rated_training", "train"), ("rated_validation", "validation"),
                        ("rated_holdout", "holdout")):
        current, flux = load_points(root / f"splits/{split}.npz")
        rated = np.abs(current) <= radius
        groups[name] = (current[rated], flux[rated])
    if list(groups) != protocol["groups"]:
        raise ValueError("the comparison input groups differ from the frozen protocol")

    import motulator.drive.gradnet as gn
    from motulator.drive import model

    map_forward = gn.FluxMap(gn.load_gradnet(paths["flux"]))
    forward = GuardedMagneticMap(map_forward, current_domain)
    inverse = GuardedMagneticMap(gn.CurrentMap(gn.load_gradnet(paths["current"])), flux_domain)
    par = model.SaturatedSynchronousMachinePars(
        n_p=pole_pairs, R_s=cfg["resistance_ohm"], psi_s_dq_fcn=forward,
    )
    limit = positive(protocol, "forward_residual_limit_wb")
    args.output.mkdir(parents=True)
    arrays, reports = {}, {}
    for name, (current, flux) in groups.items():
        group_arrays, reports[name] = compare_group(
            par, map_forward, inverse, current_domain, flux_domain, current, flux, limit,
        )
        arrays.update({f"{name}_{key}": value for key, value in group_arrays.items()})
        print(f"{name}: {reports[name]['iterated_outcomes']}", flush=True)
    points = args.output / "inverse-comparison.npz"
    np.savez_compressed(points, **arrays)
    write_json(args.output / "summary.json", {
        "protocol_sha256": file_hash(args.protocol), "guarded_protocol_sha256": guarded_digest,
        "training_sha256": training_digest, "characteristics_sha256": characteristics_digest,
        "model_sha256": fit["model_sha256"], "arrays_sha256": file_hash(points),
        "versions": {name: version(name) for name in ("motulator", "numpy", "scipy")},
        "forward_residual_limit_wb": limit,
        "upstream_initialization": {"psi_f_wb": par.psi_f, "l_d0_h": par.L_d0, "l_q0_h": par.L_q0},
        "groups": reports,
    })


if __name__ == "__main__":
    main()

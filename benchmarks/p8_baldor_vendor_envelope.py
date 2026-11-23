"""Compare guarded Baldor torque samples with its manufacturer-calculated load points."""

import argparse
import math
from importlib.metadata import version
from pathlib import Path

import numpy as np
from guarded_magnetic_map import GuardedMagneticMap
from p8_baldor_guarded_study import read_json, verify_measured_study, write_json
from p8_fit_external import file_hash
from p8_magnetic_characteristics import rated_current_grid, sampled_voltage_envelope
from p8_run_external_drive import bounds, dq_domain, load_training_domain, positive, validate_fit

LBF_FT_TO_NM = 0.45359237 * 9.80665 * 0.3048
MAP_BATCH_POINTS = 32_768


def sample_flux(forward, flux_domain, grid):
    if len(grid) <= MAP_BATCH_POINTS:
        flux = forward(grid)
        return flux, flux_domain(flux)
    flux_blocks, covered_blocks = [], []
    for start in range(0, len(grid), MAP_BATCH_POINTS):
        flux = forward(grid[start:start + MAP_BATCH_POINTS])
        flux_blocks.append(flux)
        covered_blocks.append(flux_domain(flux))
    return np.concatenate(flux_blocks), np.concatenate(covered_blocks)


def check_reference(reference, fit, radius):
    metadata = fit["source_manifests"]["train"]["metadata"]
    voltage = positive(reference, "voltage_ll_rms_v")
    current = positive(reference, "current_rms_a")
    if (reference["kind"] != "manufacturer_calculated"
            or reference["model"] != metadata["model_id"].split()[-1]
            or voltage != fit["nominal"]["voltage_v"] or current != fit["nominal"]["current_a"]
            or not math.isclose(radius, math.sqrt(2) * current, rel_tol=1e-12)):
        raise ValueError("manufacturer reference and fitted machine or current limit differ")
    return voltage


def annotate_reference(envelope, points):
    for sample, reference in zip(envelope["speeds"], points, strict=True):
        torque_reference = positive(reference, "torque_lbf_ft") * LBF_FT_TO_NM
        maximum = sample["max_sampled_torque_nm"]
        sample.update(
            speed_rpm=reference["speed_rpm"], reference_torque_nm=torque_reference,
            sampled_torque_minus_reference_nm=(
                None if maximum is None else maximum - torque_reference
            ),
            reaches_reference_in_sample=None if maximum is None else maximum >= torque_reference,
        )
    return envelope


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--measured-run", type=Path, required=True)
    parser.add_argument("--guarded-protocol", type=Path, required=True)
    parser.add_argument("--protocol", type=Path, required=True)
    parser.add_argument("--reference-pdf", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    protocol = read_json(args.protocol)
    reference = protocol["reference"]
    guarded_digest = file_hash(args.guarded_protocol)
    if guarded_digest != protocol["guarded_protocol_sha256"]:
        raise ValueError("guarded protocol differs from the frozen experiment")
    if file_hash(args.reference_pdf) != reference["sha256"]:
        raise ValueError("manufacturer PDF differs from the frozen reference")

    guarded = read_json(args.guarded_protocol)
    verify_measured_study(args.measured_run, guarded)
    cfg = guarded["drive"]
    fit, paths, pole_pairs = validate_fit(args.measured_run / "fit", cfg)
    train = args.measured_run / "splits/train.npz"
    current_hull, flux_hull, _ = load_training_domain(train, fit)
    radius = positive(cfg, "current_domain_radius_a")
    vendor_voltage = check_reference(reference, fit, radius)
    current_domain = dq_domain(bounds(cfg, "current_domain_a"), current_hull, radius)
    flux_domain = dq_domain(bounds(cfg, "flux_domain_wb"), flux_hull)
    load_points = reference["rated_full_load_points"]
    speeds = [positive(point, "speed_rpm") * math.tau / 60 for point in load_points]
    voltage_cases = {
        "manufacturer_equivalent": math.sqrt(2) * vendor_voltage,
        "previous_drive_bus": positive(cfg, "dc_voltage_v"),
    }

    import motulator.drive.gradnet as gn

    forward = GuardedMagneticMap(gn.FluxMap(gn.load_gradnet(paths["flux"])), current_domain)
    stages, arrays = [], {}
    for index, step in enumerate(protocol["grid_steps_a"]):
        grid = rated_current_grid(radius, positive({"step": step}, "step"), current_domain)
        flux, support = sample_flux(forward, flux_domain, grid)
        torque = 1.5 * pole_pairs * np.imag(grid * flux.conjugate())
        prefix = f"stage_{index}"
        arrays.update({f"{prefix}_current_dq_a": grid, f"{prefix}_flux_dq_wb": flux,
                       f"{prefix}_torque_nm": torque, f"{prefix}_flux_supported": support})
        stages.append({
            "step_a": step, "array_prefix": prefix, "rated_current_points": len(grid),
            "flux_supported_points": int(support.sum()),
            "voltage_cases": {
                name: annotate_reference(sampled_voltage_envelope(
                    grid, flux, torque, support, pole_pairs, cfg | {"dc_voltage_v": bus}, speeds,
                ), load_points) for name, bus in voltage_cases.items()
            },
        })
    args.output.mkdir(parents=True)
    points = args.output / "sampled-envelope.npz"
    np.savez_compressed(points, **arrays)
    write_json(args.output / "summary.json", {
        "protocol_sha256": file_hash(args.protocol), "guarded_protocol_sha256": guarded_digest,
        "training_sha256": file_hash(train), "model_sha256": fit["model_sha256"],
        "arrays_sha256": file_hash(points), "reference": reference,
        "voltage_cases_dc_v": voltage_cases,
        "current_radius_a": radius, "resistance_ohm": cfg["resistance_ohm"],
        "pole_pairs": pole_pairs,
        "versions": {name: version(name) for name in ("motulator", "numpy", "scipy")},
        "scope": "sampled electromagnetic torque versus manufacturer-calculated load torque",
        "grid_stages": stages,
    })
    print(f"Compared {len(load_points)} manufacturer load points on {len(stages)} current grids")


if __name__ == "__main__":
    main()

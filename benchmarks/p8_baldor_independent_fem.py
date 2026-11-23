"""Replay guarded measured-map scoring against the locked Baldor angular FEM reference."""

import argparse
import csv
import tempfile
from pathlib import Path

import numpy as np
from import_magnetic_points import CONVENTION, REQUIRED, convert
from p8_baldor_cross_source import fem_angle_grid
from p8_baldor_guarded_study import read_json, verify_measured_study, write_json
from p8_evaluate_independent_reference import run_reference
from p8_fit_external import file_hash, load_points, positive_number
from p8_run_external_drive import within_radius


def stage_reference(folder, cross, paths, rated_current):
    poles = cross["nominal"]["pole_pairs"]
    current, flux = load_points(paths["fem"])
    with np.load(paths["fem"], allow_pickle=False) as data:
        angles = data["theta_m"]
        torque_per_pair = data["tau_m"]
    if torque_per_pair.shape != current.shape or not np.isfinite(torque_per_pair).all():
        raise ValueError("FEM torque is not aligned to the documented current/angle grid")
    mesh, _, flux_at_angles = fem_angle_grid(current, flux, angles)
    _, _, torque_at_angles = fem_angle_grid(current, torque_per_pair, angles)
    measurement_current, _ = load_points(paths["measurement"])
    rated = measurement_current[within_radius(measurement_current, rated_current)]
    if len(rated) != 121 or not np.isin(rated, mesh).all():
        raise ValueError("rated overlap differs from the frozen 121-point current grid")
    rows = np.searchsorted(mesh, np.sort(rated))
    flux = flux_at_angles[rows].mean(axis=1)
    torque = poles * torque_at_angles[rows].mean(axis=1)
    csv_path = folder / "reference.csv"
    with csv_path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow((*REQUIRED, "torque_Nm"))
        writer.writerows((i.real, i.imag, f.real, f.imag, tau)
                         for i, f, tau in zip(mesh[rows], flux, torque, strict=True))
    metadata = folder / "reference-metadata.json"
    write_json(metadata, {
        "source_software": "Aalto Electric Drives Baldor angular FEM dataset",
        "source_version": cross["upstream_commit"], "upstream_npz_sha256": file_hash(paths["fem"]),
        "model_id": cross["model_id"], "pole_pairs": poles, "reference_kind": "fem",
        "temperature_c": None, "temperature_note": "not supplied in the published NPZ",
        "dq_convention": CONVENTION, "phase_sequence": "unspecified in the published NPZ",
        "domain": "121 rated currents common to the FEM and published measurement meshes",
        "torque_convention": "electromagnetic_total_Nm",
        "reference_transform": (
            "mean of 30 samples at 0:2:58 electrical degrees, then multiply tau_m by pole pairs"
        ),
    })
    reference = folder / "reference.npz"
    convert(csv_path, metadata, reference)
    return reference


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--upstream-root", type=Path, required=True)
    parser.add_argument("--measured-run", type=Path, required=True)
    parser.add_argument("--cross-protocol", type=Path, required=True)
    parser.add_argument("--protocol", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        raise ValueError("output path must not already exist")
    protocol = read_json(args.protocol)
    if file_hash(args.cross_protocol) != protocol["cross_source_protocol_sha256"]:
        raise ValueError("cross-source inputs differ from the frozen FEM reference")
    cross = read_json(args.cross_protocol)
    paths = {key: args.upstream_root / cross["files"][key]["path"]
             for key in ("fem", "measurement")}
    for key, path in paths.items():
        if file_hash(path) != cross["files"][key]["sha256"]:
            raise ValueError(f"{key} differs from the frozen source")
    verify_measured_study(args.measured_run, protocol)
    fit_dir = args.measured_run / "fit"
    if file_hash(fit_dir / "summary.json") != protocol["fit_summary_sha256"]:
        raise ValueError("measured fit differs from the frozen comparison")
    fit = read_json(fit_dir / "summary.json")
    flux_base = positive_number(fit, "base_flux_wb")
    torque_base = positive_number(fit["nominal"], "torque_nm")
    limits = {key: positive_number(protocol["limits_pu"], key)
              * (flux_base if key.startswith("flux_") else torque_base)
              for key in protocol["limits_pu"]}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".p8-baldor-fem-", dir=args.output.parent) as tmp:
        folder = Path(tmp) / "study"
        folder.mkdir()
        reference = stage_reference(folder, cross, paths, positive_number(fit, "base_current_a"))
        scoring_protocol = folder / "scoring-protocol.json"
        write_json(scoring_protocol, {
            "study_protocol_sha256": file_hash(args.protocol),
            "fit_summary_sha256": protocol["fit_summary_sha256"],
            "reference_sha256": file_hash(reference), "limits": limits,
        })
        splits = args.measured_run / "splits"
        report = run_reference(
            fit_dir, splits / "train.npz", splits / "validation.npz",
            reference, scoring_protocol, folder / "comparison",
        )
        folder.rename(args.output)
    print(f"Scored {report['covered_points']} of {report['points']} FEM points")
    if not report["passed"]:
        raise SystemExit("Baldor FEM reference coverage or error budget failed")


if __name__ == "__main__":
    main()

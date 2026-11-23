"""Replay the Baldor FEM points as labeled synthetic two-speed bench windows."""

import argparse
import csv
import json
import math
import tempfile
from pathlib import Path

import numpy as np
from p8_evaluate_independent_reference import run_reference
from p8_fit_external import file_hash, load_points, load_source_manifest
from p8_reduce_two_speed_capture import FIELDS, run_capture, write_json

LIMITS = {
    "min_speed_separation_rpm": 400, "max_current_mismatch_a": 0.015,
    "max_target_current_error_a": 0.010, "max_temperature_mismatch_c": 0.50,
    "max_temperature_deviation_c": 1.0, "max_flux_instrument_bound_wb": 0.002,
    "max_torque_mismatch_nm": 0.20,
}
ERRORS = {
    "voltage_v": 0.025, "current_a": 0.003, "speed_rpm": 0.15,
    "temperature_c": 0.10, "phase_resistance_ohm": 0.001, "torque_nm": 0.030,
}


def write_fixture(folder, current, flux, torque, metadata, *, drift):
    folder.mkdir()
    capture = folder / "capture.csv"
    source = folder / "capture-metadata.json"
    protocol = folder / "capture-protocol.json"
    targets = {}
    with capture.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(("point_id", "window_id", *FIELDS, "torque_Nm"))
        for index, (i, psi, tau) in enumerate(zip(current, flux, torque, strict=True)):
            point = f"P{index + 1:03}"
            targets[point] = [i.real, i.imag]
            direction = 1 if index % 2 == 0 else -1
            for step, nominal_rpm in enumerate((350, 800)):
                sign = 1 - 2 * step
                rpm = direction * nominal_rpm
                omega = rpm * 2 * math.pi * metadata["pole_pairs"] / 60
                resistance = 0.63 + 0.0002 * step
                actual_voltage = resistance * i + 1j * omega * psi
                observed_voltage = actual_voltage + (0.6 - 1j) + sign * (0.011 - 0.007j)
                observed_current = i + sign * complex(1 / 1024, -1 / 2048)
                temperature = 25 + 0.12 * step + (2 if drift and index == 0 and step else 0)
                writer.writerow((
                    point, f"{point}-{step + 1}", observed_current.real, observed_current.imag,
                    observed_voltage.real, observed_voltage.imag, rpm + 0.07 * sign,
                    temperature, resistance + 0.0005 * sign, tau + 0.015 * sign,
                ))
    write_json(source, metadata | {"acquisition_id": f"baldor-fem-replay-{folder.name}"})
    write_json(protocol, {
        "capture_csv_sha256": file_hash(capture), "capture_metadata_sha256": file_hash(source),
        "targets_current_dq_a": targets, "limits": LIMITS, "instrument_error_per_window": ERRORS,
    })
    return run_capture(capture, source, protocol, folder / "reduction")


def replay(fem_run, measured_run, output):
    if output.exists():
        raise ValueError("output path must not already exist")
    seed = fem_run / "reference.npz"
    previous_protocol = json.loads((fem_run / "scoring-protocol.json").read_text(encoding="utf-8"))
    if file_hash(seed) != previous_protocol["reference_sha256"]:
        raise ValueError("FEM seed does not match its scoring protocol")
    origin = load_source_manifest(seed)["metadata"]
    if origin["reference_kind"] != "fem" or origin["model_id"] != "Baldor ECS101M0H7EF4":
        raise ValueError("replay requires the published Baldor FEM scoring run")
    current, flux = load_points(seed)
    with np.load(seed, allow_pickle=False) as data:
        torque = data["torque_total_nm"]
    if len(current) != 121 or torque.shape != current.shape or not np.isfinite(torque).all():
        raise ValueError("replay requires the 121-point Baldor reference with aligned torque")
    metadata = origin | {
        "source_software": "OEAL Baldor FEM seeded two-speed replay", "source_version": "1",
        "temperature_c": 25, "reference_kind": "synthetic", "phase_sequence": "abc",
        "window_definition": "synthetic steady means at signed mechanical speed magnitudes 350/800",
        "angle_reference": "unchanged FEM rotor dq coordinates",
        "voltage_basis": "synthetic terminal voltage from FEM flux plus bounded perturbation",
        "resistance_basis": "synthetic phase resistance with per-window perturbation",
        "torque_basis": "FEM total electromagnetic torque plus bounded synthetic perturbation",
        "fem_seed_reference_sha256": file_hash(seed),
    }
    metadata.pop("temperature_note", None)
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".p8-capture-replay-", dir=output.parent) as tmp:
        folder = Path(tmp) / "replay"
        folder.mkdir()
        clean = folder / "nominal"
        rejected = folder / "temperature-drift"
        accepted = write_fixture(clean, current, flux, torque, metadata, drift=False)
        failure = write_fixture(rejected, current, flux, torque, metadata, drift=True)
        if (not accepted["passed"] or failure["qualified_points"] != len(current) - 1
                or failure["pairs"]["P001"]["checks"]["temperature_match"]
                or (rejected / "reduction/reference.npz").exists()):
            raise ValueError("capture acceptance or drift rejection did not match the replay case")

        reference = clean / "reduction/reference.npz"
        restored_current, restored_flux = load_points(reference)
        error = np.abs(restored_flux - flux)
        per_point_bound = np.array([point["flux_instrument_bound_wb"]
                                    for point in accepted["pairs"].values()])
        if not np.array_equal(current, restored_current) or np.any(error > per_point_bound):
            raise ValueError("recovered current or flux falls outside the replay expectation")

        scoring_protocol = clean / "scoring-protocol.json"
        identity = {
            "fit_summary_sha256": previous_protocol["fit_summary_sha256"],
            "reference_sha256": file_hash(reference),
        }
        receipt = clean / "phase-alignment.json"
        write_json(receipt, identity | {
            "fit_phase_sequence": origin["phase_sequence"],
            "reference_phase_sequence": metadata["phase_sequence"],
            "rotor_d_axis_evidence": "synthetic capture uses the seed's rotor d axis unchanged",
            "positive_q_torque_evidence": "synthetic capture retains seed q and torque signs",
        })
        write_json(scoring_protocol, previous_protocol | identity | {
            "seed_scoring_protocol_sha256": file_hash(fem_run / "scoring-protocol.json"),
            "capture_protocol_sha256": accepted["protocol_sha256"],
            "phase_alignment_sha256": file_hash(receipt),
        })
        splits = measured_run / "splits"
        score = run_reference(measured_run / "fit", splits / "train.npz", splits / "validation.npz",
                              reference, scoring_protocol, clean / "comparison",
                              phase_alignment_path=receipt)
        summary = {
            "reference_kind": "synthetic", "fem_seed_reference_sha256": file_hash(seed),
            "capture_qualified_points": accepted["qualified_points"],
            "points_inside_training_hull": score["covered_points"],
            "recovered_flux_rmse_against_seed_wb": float(np.sqrt(np.mean(error**2))),
            "recovered_flux_max_error_against_seed_wb": float(error.max()),
            "reference_instrument_error_bounds": accepted["reference_instrument_error_bounds"],
            "temperature_drift_qualified_points": failure["qualified_points"],
            "temperature_drift_reference_generated": False,
            "model_score_passed": score["passed"], "model_score_checks": score["checks"],
        }
        write_json(folder / "summary.json", summary)
        folder.rename(output)
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fem-run", required=True, type=Path)
    parser.add_argument("--measured-run", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    print(json.dumps(replay(args.fem_run, args.measured_run, args.output), indent=2))


if __name__ == "__main__":
    main()

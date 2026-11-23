"""Score forward magnetic flux and electromagnetic torque against a separate reference."""

import argparse
import json
import tempfile
from importlib.metadata import version
from pathlib import Path

import numpy as np
from guarded_magnetic_map import GuardedMagneticMap, TrainingHull
from p8_evaluate_final_holdout import verify_fit_inputs
from p8_fit_external import evaluate, file_hash, load_points, load_source_manifest, positive_number

METRICS = {
    "flux_rmse_wb": ("flux_wb", "rmse"), "flux_max_wb": ("flux_wb", "max"),
    "torque_rmse_nm": ("torque_nm", "rmse"), "torque_max_nm": ("torque_nm", "max"),
}


def check_reference_source(manifest, fit):
    metadata = manifest["metadata"]
    if metadata.get("reference_kind") not in ("measured", "fem", "synthetic"):
        raise ValueError("reference_kind must be measured, fem or synthetic")
    if (manifest.get("source_torque_included") is not True
            or metadata.get("torque_convention") != "electromagnetic_total_Nm"):
        raise ValueError("reference must declare total electromagnetic torque in Nm")
    training = fit["source_manifests"]["train"]["metadata"]
    for key in ("model_id", "pole_pairs", "dq_convention", "phase_sequence"):
        if metadata[key] != training[key]:
            raise ValueError(f"incompatible reference metadata: {key}")
    origin = metadata.get("upstream_npz_sha256")
    if origin is not None and (not isinstance(origin, str) or len(origin) != 64
                               or any(c not in "0123456789abcdef" for c in origin)):
        raise ValueError("reference upstream_npz_sha256 must be a lowercase SHA-256 digest")
    for source in fit["source_manifests"].values():
        fitted_origin = source["metadata"].get("upstream_npz_sha256")
        if (manifest["source_csv_sha256"] == source["source_csv_sha256"]
                or (origin is not None and origin == fitted_origin)):
            raise ValueError("reference reuses a recorded training or validation data source")
    temperatures = (training["temperature_c"], metadata["temperature_c"])
    if None in temperatures:
        return "unknown"
    return "matched" if temperatures[0] == temperatures[1] else "different"


def load_reference(path, fit):
    manifest = load_source_manifest(path)
    temperature = check_reference_source(manifest, fit)
    current, flux = load_points(path)
    with np.load(path, allow_pickle=False) as data:
        if "torque_total_nm" not in data:
            raise ValueError("reference has no torque_total_nm array")
        torque = data["torque_total_nm"]
    if (torque.shape != current.shape or torque.dtype.kind not in "iuf"
            or not np.isfinite(torque).all() or len(np.unique(current)) != len(current)):
        raise ValueError("reference currents must be unique and torque must be finite and aligned")
    return manifest, temperature, current, flux, torque


def score_reference(forward, hull, current, flux, torque, pole_pairs, bases, limits):
    inside = hull.contains(current)
    estimated_flux = np.full(current.shape, complex(np.nan, np.nan))
    estimated_torque = np.full(current.shape, np.nan)
    guarded = GuardedMagneticMap(forward, hull.contains)
    if inside.any():
        estimated_flux[inside] = guarded(current[inside])
        estimated_torque[inside] = (
            1.5 * pole_pairs * np.imag(current[inside] * estimated_flux[inside].conj())
        )
    torque_from_reference_flux = 1.5 * pole_pairs * np.imag(current * flux.conj())
    errors = {}
    for key, target, prediction in (
        ("flux_wb", flux, estimated_flux), ("torque_nm", torque, estimated_torque),
    ):
        if inside.any():
            metrics = evaluate(target[inside], prediction[inside])
            metrics["mae"] = float(np.mean(np.abs(prediction[inside] - target[inside])))
            metrics["rmse_pu"] = metrics["rmse"] / bases[key]
            errors[key] = metrics
        else:
            errors[key] = None
    checks = {"all_reference_currents_in_training_hull": bool(inside.all())}
    for name, (quantity, metric) in METRICS.items():
        result = errors[quantity]
        checks[name] = result is not None and result[metric] <= limits[name]
    report = {
        "points": len(current), "covered_points": int(inside.sum()), "errors_on_covered": errors,
        "reference_flux_torque_consistency": evaluate(torque, torque_from_reference_flux),
        "checks": checks, "passed": all(checks.values()),
    }
    arrays = {
        "current_dq_a": current, "reference_flux_dq_wb": flux, "reference_torque_nm": torque,
        "inside_current_training_hull": inside, "predicted_flux_dq_wb": estimated_flux,
        "predicted_torque_nm": estimated_torque,
        "torque_from_reference_flux_nm": torque_from_reference_flux,
    }
    return report, arrays


def run_reference(fit_dir, train_path, validation_path, reference_path, protocol_path, output):
    if output.exists():
        raise ValueError("output path must not already exist")
    protocol = json.loads(protocol_path.read_text(encoding="utf-8"))
    identity = {
        "fit_summary_sha256": file_hash(fit_dir / "summary.json"),
        "reference_sha256": file_hash(reference_path),
    }
    for key, digest in identity.items():
        if protocol.get(key) != digest:
            raise ValueError(f"{key} differs from the frozen reference protocol")
    limits = {key: positive_number(protocol["limits"], key) for key in METRICS}
    fit, models, train, validation = verify_fit_inputs(fit_dir, train_path, validation_path)
    manifest, temperature, current, flux, torque = load_reference(reference_path, fit)
    bases = {"flux_wb": positive_number(fit, "base_flux_wb"),
             "torque_nm": positive_number(fit["nominal"], "torque_nm")}
    hull = TrainingHull(train[0])

    import motulator.drive.gradnet as gn

    report, arrays = score_reference(
        gn.FluxMap(gn.load_gradnet(models["flux"])), hull, current, flux, torque,
        fit["nominal"]["pole_pairs"], bases, limits,
    )
    overlap = {}
    canonical_current = current.real + 1j * np.abs(current.imag)
    for role, points in (("train", train[0]), ("validation", validation[0])):
        canonical_points = points.real + 1j * np.abs(points.imag)
        overlap[role] = int(np.count_nonzero(np.isin(canonical_current, canonical_points)))

    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".p8-reference-", dir=output.parent) as tmp:
        folder = Path(tmp) / "report"
        folder.mkdir()
        raw = folder / "predictions.npz"
        np.savez_compressed(raw, **arrays)
        report.update(
            **identity, protocol_sha256=file_hash(protocol_path),
            fit_input_sha256=fit["input_sha256"], model_sha256=fit["model_sha256"],
            reference_manifest=manifest, reference_kind=manifest["metadata"]["reference_kind"],
            temperature_match=temperature, exact_or_q_reflected_current_overlap=overlap,
            bases=bases, limits=limits, predictions_sha256=file_hash(raw),
            versions={name: version(name) for name in ("motulator", "numpy", "scipy")},
            scope="covered-point numerical comparison; reference provenance is declared",
        )
        (folder / "summary.json").write_text(json.dumps(report, indent=2, allow_nan=False),
                                             encoding="utf-8")
        folder.rename(output)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fit-dir", type=Path, required=True)
    parser.add_argument("--train", type=Path, required=True)
    parser.add_argument("--validation", type=Path, required=True)
    parser.add_argument("--reference", type=Path, required=True)
    parser.add_argument("--protocol", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    report = run_reference(
        args.fit_dir, args.train, args.validation, args.reference, args.protocol, args.output,
    )
    print(json.dumps(report, indent=2))
    if not report["passed"]:
        raise SystemExit("independent reference coverage or error budget failed")


if __name__ == "__main__":
    main()

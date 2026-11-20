"""Run a frozen measured-map spatial holdout with the existing P8 entry points."""

import argparse
import csv
import json
import os
import subprocess
import sys
from importlib.metadata import version
from pathlib import Path

import numpy as np
from import_magnetic_points import CONVENTION, REQUIRED
from p8_fit_external import file_hash, load_points, positive_number
from p8_split_points import split_points


def write_json(path, value):
    path.write_text(json.dumps(value, indent=2), encoding="utf-8")


def prepare_inputs(output, current, flux, cfg, source, source_hash, source_software, base):
    q = np.abs(current.imag)
    held = np.isin(q, cfg["holdout_abs_iq_a"])
    rated = np.abs(current) <= cfg["rated_current_limit_pu"] * base.i
    roles = np.full(current.shape, "train", dtype="<U10")
    roles[q == cfg["validation_abs_iq_a"]] = "validation"
    roles[held] = "excluded"
    roles[held & rated] = "holdout"
    if "training_grid_step_a" in cfg:
        step = positive_number(cfg, "training_grid_step_a")
        axes = np.stack((current.real, current.imag))
        snapped = step * np.rint(axes / step)
        tolerance = 64 * np.finfo(float).eps * max(1.0, np.max(np.abs(axes)))
        on_grid = np.all(np.abs(axes - snapped) <= tolerance, axis=0)
        roles[(roles == "train") & ~on_grid] = "excluded"
    counts = {label: int(np.count_nonzero(roles == label)) for label in np.unique(roles)}
    if counts != cfg["expected_counts"]:
        raise ValueError(f"measured point counts differ from the frozen protocol ({counts})")
    output.mkdir(parents=True)
    points = output / "points.csv"
    role_map = output / "upstream-row-roles.csv"
    with (points.open("w", newline="", encoding="utf-8") as stream,
          role_map.open("w", newline="", encoding="utf-8") as mapping):
        writer = csv.writer(stream)
        rows = csv.writer(mapping)
        writer.writerow([*REQUIRED, "split"])
        rows.writerow(["upstream_flat_index", "role", "included_csv_record_number"])
        record = 2
        for index, (i, psi, role) in enumerate(zip(current, flux, roles, strict=True)):
            if role == "excluded":
                rows.writerow([index, role, ""])
                continue
            writer.writerow([i.real, i.imag, psi.real, psi.imag, role])
            rows.writerow([index, role, record])
            record += 1

    metadata = output / "metadata.json"
    write_json(metadata, {
        "source_software": source_software,
        "source_version": source["upstream_commit"], "upstream_npz_sha256": source_hash,
        "model_id": source["model_id"], "pole_pairs": source["nominal"]["pole_pairs"],
        "temperature_c": None, "temperature_note": "not supplied in the published NPZ",
        "dq_convention": CONVENTION, "phase_sequence": "unspecified in the published NPZ",
        "domain": "published measured grid only",
        "holdout_current_limit_pu": cfg["rated_current_limit_pu"],
    })
    write_json(output / "nominal.json", source["nominal"])
    units = cfg["error_budget_pu"]
    write_json(output / "budget.json", {
        "flux_rmse_wb": units["flux_rmse"] * base.psi, "flux_max_wb": units["flux_max"] * base.psi,
        "current_rmse_a": units["current_rmse"] * base.i,
        "current_max_a": units["current_max"] * base.i,
    })
    split_points(points, metadata, output / "splits")


def main(default_source=None, default_source_software=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--upstream-root", type=Path, required=True)
    parser.add_argument("--protocol", type=Path, required=True)
    parser.add_argument("--source-protocol", type=Path, required=default_source is None)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    output = args.output
    if output.exists():
        raise ValueError("output path must not already exist")
    cfg = json.loads(args.protocol.read_text(encoding="utf-8"))
    source_path = args.source_protocol or args.protocol.with_name(default_source)
    if file_hash(source_path) != cfg["source_protocol_sha256"]:
        raise ValueError("source protocol differs from the frozen source")
    source = json.loads(source_path.read_text(encoding="utf-8"))
    source_software = source.get("source_software", default_source_software)
    if not source_software:
        raise ValueError("source protocol must identify the source software")
    measurement = source["files"]["measurement"]
    path = args.upstream_root / measurement["path"]
    source_hashes = {}
    for name in ("measurement", *cfg.get("additional_source_files", ())):
        entry = source["files"][name]
        digest = file_hash(args.upstream_root / entry["path"])
        if digest != entry["sha256"]:
            raise ValueError(f"{name} source SHA-256 differs from the frozen protocol")
        source_hashes[name] = digest
    source_hash = source_hashes["measurement"]
    versions = {name: version(name) for name in cfg["versions"]}
    for name, required in cfg["versions"].items():
        if versions[name].split("+", 1)[0] != required:
            raise ValueError(f"installed {name} differs from the frozen protocol")

    from motulator.drive.utils import BaseValues, NominalValues

    nominal = source["nominal"]
    base = BaseValues.from_nominal(NominalValues(
        U=nominal["voltage_v"], I=nominal["current_a"], f=nominal["frequency_hz"],
        P=nominal["power_w"], tau=nominal["torque_nm"],
    ), n_p=nominal["pole_pairs"])
    current, flux = load_points(path)
    prepare_inputs(output, current, flux, cfg, source, source_hash, source_software, base)
    locked_names = ("splits/train.npz", "splits/validation.npz", "splits/holdout.npz",
                    "nominal.json", "budget.json", "upstream-row-roles.csv")
    hashes = {name: file_hash(output / name) for name in locked_names}
    frozen = {
        "model_id": source["model_id"], "protocol_sha256": file_hash(args.protocol),
        "source_npz_sha256": source_hash, "versions": versions, "inputs_sha256": hashes,
        "counts": cfg["expected_counts"], "epochs": cfg["epochs"], "upstream_seed": 42,
        "threads": {key: os.environ.get(key) for key in (
            "OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS",
        )},
    }
    if cfg.get("additional_source_files"):
        frozen["source_files_sha256"] = source_hashes
    write_json(output / "frozen-inputs.json", frozen)
    scripts = Path(__file__).resolve().parent
    split_args = ["--train", str(output / "splits/train.npz"),
                  "--validation", str(output / "splits/validation.npz")]
    with (output / "fit.log").open("w", encoding="utf-8") as log:
        subprocess.run([
            sys.executable, str(scripts / "p8_fit_external.py"), *split_args,
            "--nominal", str(output / "nominal.json"), "--epochs", str(cfg["epochs"]),
            "--output", str(output / "fit"),
        ], check=True, stdout=log, stderr=subprocess.STDOUT)
    if any(file_hash(output / name) != digest for name, digest in hashes.items()):
        raise ValueError("inputs changed between the freeze and final scoring")
    with (output / "holdout.log").open("w", encoding="utf-8") as log:
        result = subprocess.run([
            sys.executable, str(scripts / "p8_evaluate_final_holdout.py"), *split_args,
            "--fit-dir", str(output / "fit"), "--holdout", str(output / "splits/holdout.npz"),
            "--budget", str(output / "budget.json"), "--output", str(output / "holdout"),
        ], check=False, stdout=log, stderr=subprocess.STDOUT)
    evidence = output / "holdout/summary.json"
    if not evidence.is_file():
        raise RuntimeError(f"final scoring did not produce evidence, see {output / 'holdout.log'}")
    report = json.loads(evidence.read_text(encoding="utf-8"))
    expected = cfg["expected_counts"]["holdout"]
    if result.returncode != (0 if report["passed"] else 1) or report["points"] != expected:
        raise ValueError("final scoring status or point count differs from the report")
    coverage = report["training_coverage"]
    coverage_checks = {key: coverage[key]["coverage"]["inside"]["points"] == expected
                       for key in ("flux_wb", "current_a")}
    summary = {
        "input_snapshot_sha256": file_hash(output / "frozen-inputs.json"),
        "holdout_summary_sha256": file_hash(evidence), "holdout_points": expected,
        "error_budget_checks": report["checks"], "training_hull_checks": coverage_checks,
        "passed": report["passed"] and all(coverage_checks.values()),
        "evidence_scope": "single-source spatial holdout on previously published measurements",
    }
    write_json(output / "summary.json", summary)
    print(json.dumps(summary, indent=2))
    if not summary["passed"]:
        raise SystemExit("rated measured-map holdout screening failed")


if __name__ == "__main__":
    main()

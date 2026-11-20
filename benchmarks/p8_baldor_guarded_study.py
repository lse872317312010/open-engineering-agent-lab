"""Replay the frozen guarded Baldor drive cases with the fitted measured maps."""

import argparse
import json
import subprocess
import sys
from pathlib import Path

import numpy as np
from guarded_magnetic_map import GuardedMagneticMap, MagneticDomainError
from p8_fit_external import file_hash
from p8_run_external_drive import (
    bounds,
    dq_domain,
    load_training_domain,
    validate_final_evidence,
    validate_fit,
)


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def write_json(path, value):
    path.write_text(json.dumps(value, indent=2), encoding="utf-8")


def verify_measured_study(root, protocol):
    study = read_json(root / "summary.json")
    snapshot = root / "frozen-inputs.json"
    evidence = root / "holdout/summary.json"
    if (study.get("passed") is not True
            or study["input_snapshot_sha256"] != file_hash(snapshot)
            or study["holdout_summary_sha256"] != file_hash(evidence)):
        raise ValueError("the measured-map study evidence is missing or did not pass")
    frozen = read_json(snapshot)
    if frozen["protocol_sha256"] != protocol["measured_protocol_sha256"]:
        raise ValueError("the measured-map study does not use the frozen holdout protocol")
    if any(file_hash(root / name) != digest for name, digest in frozen["inputs_sha256"].items()):
        raise ValueError("the measured-map study inputs changed after the freeze")
    fit_dir = root / "fit"
    validate_final_evidence(fit_dir, read_json(fit_dir / "summary.json"),
                            root / "splits/holdout.npz", root / "budget.json", evidence)


def probe_builtin_startup(train, fit, paths, pole_pairs, cfg):
    import motulator.drive.gradnet as gn
    from motulator.drive import model

    _, flux_hull, _ = load_training_domain(train, fit)
    inverse = GuardedMagneticMap(
        gn.CurrentMap(gn.load_gradnet(paths["current"])),
        dq_domain(bounds(cfg, "flux_domain_wb"), flux_hull),
    )
    try:
        model.SaturatedSynchronousMachinePars(
            n_p=pole_pairs, R_s=cfg["resistance_ohm"], i_s_dq_fcn=inverse,
        )
    except MagneticDomainError:
        return {"status": "domain_rejection", "first_rejection": inverse.first_rejection,
                "accepted_queries": inverse.evaluations}
    return {"status": "completed", "accepted_queries": inverse.evaluations}


def summarize_trajectory(folder, cfg, pole_pairs):
    from scipy.integrate import trapezoid

    path = folder / "trajectory.npz"
    with np.load(path, allow_pickle=False) as data:
        time = data["time_s"]
        current, flux = data["current_dq_a"], data["flux_dq_wb"]
        speed, torque = data["speed_rad_s"], data["torque_nm"]
    formula = 1.5 * pole_pairs * np.imag(current * flux.conj())
    load_time = cfg.get("load_step_time_s", time[-1])
    load_impulse = cfg.get("load_step_nm", 0) * max(0.0, time[-1] - max(time[0], load_time))
    integrated_torque = trapezoid(torque, time)
    momentum_change = cfg["inertia_kg_m2"] * (speed[-1] - speed[0])
    return {
        "trajectory_sha256": file_hash(path), "terminal_speed_rad_s": float(speed[-1]),
        "peak_current_a": float(np.max(np.abs(current))),
        "peak_torque_nm": float(np.max(np.abs(torque))),
        "torque_formula_max_difference_nm": float(np.max(np.abs(torque - formula))),
        "saved_sample_impulse_residual_nm_s": float(
            integrated_torque - load_impulse - momentum_change
        ),
    }


def run_case(output, name, cfg, drive_args, pole_pairs):
    config_path = output / f"{name}.json"
    write_json(config_path, cfg)
    folder = output / name
    with (output / f"{name}.log").open("w", encoding="utf-8") as log:
        result = subprocess.run([
            *drive_args, "--config", str(config_path), "--output", str(folder),
        ], check=False, stdout=log, stderr=subprocess.STDOUT)
    evidence = folder / ("summary.json" if result.returncode == 0 else "failure.json")
    if not evidence.is_file():
        return {"status": "error", "exit_code": result.returncode,
                "log": f"{name}.log"}
    report = read_json(evidence)
    response = {"exit_code": result.returncode, "evidence_sha256": file_hash(evidence),
                "solver_flux_audit": report["solver_flux_audit"],
                "initialization": report["initialization"]}
    if result.returncode == 0:
        trajectory = summarize_trajectory(folder, cfg, pole_pairs)
        response.update(status="completed", trajectory=trajectory)
    else:
        response.update(
            status="domain_rejection" if report["error_type"] == "MagneticDomainError" else "error",
            stage=report["stage"], message=report["message"],
            inverse_map_first_rejection=report["inverse_map_first_rejection"],
            forward_map_first_rejection=report["forward_map_first_rejection"],
        )
    return response


def drive_command(measured_run):
    driver = Path(__file__).resolve().with_name("p8_run_external_drive.py")
    return [sys.executable, str(driver), "--fit-dir", str(measured_run / "fit"),
            "--holdout", str(measured_run / "splits/holdout.npz"),
            "--holdout-budget", str(measured_run / "budget.json"),
            "--final-evidence", str(measured_run / "holdout/summary.json"),
            "--training-domain", str(measured_run / "splits/train.npz")]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--measured-run", type=Path, required=True)
    parser.add_argument("--protocol", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    measured_run, output = args.measured_run, args.output
    protocol = read_json(args.protocol)
    verify_measured_study(measured_run, protocol)
    cfg = protocol["drive"]
    fit, paths, pole_pairs = validate_fit(measured_run / "fit", cfg)
    training = measured_run / "splits/train.npz"
    startup = probe_builtin_startup(training, fit, paths, pole_pairs, cfg)
    output.mkdir(parents=True)
    write_json(output / "builtin-startup.json", startup)
    drive_args = drive_command(measured_run)
    families = {"rated_reference": cfg, "reference_with_margin": cfg | {
        "current_limit_a": cfg["current_limit_a"] * protocol["reference_current_fraction"],
    }}
    results = {}
    for family, defaults in families.items():
        folder = output / family
        folder.mkdir()
        results[family] = {}
        for name, config in protocol["drive_cases"].items():
            case = run_case(folder, name, defaults | config, drive_args, pole_pairs)
            results[family][name] = case
            print(f"{family}/{name} {case['status']}", flush=True)
    report = {"protocol_sha256": file_hash(args.protocol), "training_sha256": file_hash(training),
              "model_sha256": fit["model_sha256"], "builtin_startup": startup, "cases": results,
              "scope": "numerical simulation with declared geometric support"}
    write_json(output / "summary.json", report)
    if any(case["status"] == "error" for family in results.values() for case in family.values()):
        raise SystemExit("one or more drive cases failed outside the declared guard paths")


if __name__ == "__main__":
    main()

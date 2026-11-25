"""Run and independently score an editable SPMSM_001 experiment from the portable kit."""

import argparse
import hashlib
import json
import math
import os
import subprocess
import sys
from pathlib import Path

from p7_live_field_loop import write_json
from p7_slotted_encoder_load import load_protocol
from p7_slotted_reversal_report import solve_point
from p7_slotted_start_angle_report import calibrated_offset
from p7_slotted_torque_disturbance_report import scored_disturbance

SCHEMA = "oeal.drive-request.v1"
RESULT_SCHEMA = "oeal.drive-result.v1"
FIELDS = {"schema", "profile", "load_mnm", "bandwidth_rad_s", "target_mnm"}
DEFAULT_KIT = Path(__file__).resolve().parents[1]
REFERENCE_CURRENT = (0., .5196152422706632, -.5196152422706632)


def protocol(kit, request):
    if (not isinstance(request, dict) or set(request) != FIELDS or request["schema"] != SCHEMA
            or request["profile"] not in ("early", "late")):
        raise ValueError("expected a v1 drive request and a known early/late sensor profile")
    for key in ("load_mnm", "bandwidth_rad_s", "target_mnm"):
        value = request[key]
        if type(value) not in (int, float) or not math.isfinite(value):
            raise ValueError(f"{key} must be a finite number")
    if request["load_mnm"] < 0 or request["bandwidth_rad_s"] <= 0 or request["target_mnm"] >= 0:
        raise ValueError("use a nonnegative opposing load, positive bandwidth and negative target")
    case = load_protocol(kit / "evidence/static-scan.json", request["profile"], request["load_mnm"])
    case["controller_bandwidth_rad_s"] = request["bandwidth_rad_s"]
    case["reverse_torque_map"]["target_torque_nm"] = request["target_mnm"] / 1000
    return case


def average_torque_per_tick(field, previous_nm, ticks, period_s):
    """Integrate the endpoint torques with the trapezoid convention of the mechanical step."""
    integral = [0.] * ticks
    duration = [0.] * ticks
    for tick, dt, torque in zip(field["tick"], field["dwell_s"], field["torque_nm"], strict=True):
        i = int(tick)
        if i != tick or not 0 <= i < ticks or dt <= 0:
            raise ValueError("invalid torque integration interval")
        integral[i] += .5 * (previous_nm + torque) * dt
        duration[i] += dt
        previous_nm = torque
    if any(not math.isclose(t, period_s, rel_tol=0., abs_tol=1e-14) for t in duration):
        raise ValueError("incomplete control period in torque trace")
    return [value / t for value, t in zip(integral, duration, strict=True)]


def score_result(kit, request, run, point):
    case = protocol(kit, request)
    provenance = json.loads((run / "provenance.json").read_text())
    digest = provenance["xfemm_binary_sha256"]
    bundle = kit / "model"
    zero = calibrated_offset(run, bundle, field_dir="field-reference")
    score, signature, trace, data = scored_disturbance(
        "user-run", run, case, bundle, point, zero, digest)
    if data["static_point"]["current_abc_a"] != list(REFERENCE_CURRENT) or (
            data["static_point"]["relative_mechanical_deg"] != 0.):
        raise ValueError("the independent reference point has the wrong excitation or angle")
    field = data["switching"]
    thermal = data["thermal"]
    trace.update({key: field[key] for key in (
        "i_a_a", "i_b_a", "i_c_a", "flux_a_wb", "flux_b_wb", "flux_c_wb",
        "start_s", "v_alpha_v", "v_beta_v", "gate_a", "gate_b", "gate_c", "load_nm")})
    trace.update({key: thermal[key] for key in ("resistance_ohm_next", "temp_a_c",
                                                "temp_b_c", "temp_c_c")})
    control = data["control"]
    trace.update({key: control[key] for key in ("duty_a", "duty_b", "duty_c", "vd_command_v",
                                                "vq_command_v")})
    trace["control_start_s"] = control["start_s"]
    mean_torque = average_torque_per_tick(field, data["initial"]["torque_nm"],
                                          case["control_ticks"], case["sample_period_s"])
    trace["mean_torque_nm"] = mean_torque
    score["last_period_mean_torque_nm"] = mean_torque[-1]
    score["last_period_torque_error_nm"] = mean_torque[-1] - score["target_torque_nm"]
    checks = dict(data["metrics"]["checks"], reference_limit=score["reference_limit_pass"],
                  angle_in_map=score["outside_angle_samples"] == 0)
    if score["passed"] != all(checks.values()):
        raise ValueError("overall decision disagrees with the replay gates")
    sources = {name: hashlib.sha256((run / name).read_bytes()).hexdigest()
               for name in ("input.json", "control.csv", "switching.csv", "thermal.csv",
                            "torque-reference.csv", "sensor-angle.csv", "summary.json")}
    summary = data["summary"]
    return {
        "schema": RESULT_SCHEMA, "motor": "SPMSM_001", "request": request,
        "input": case, "score": score, "checks": checks, "traces": trace,
        "static_point": data["static_point"], "controller": summary["controller"],
        "source_sha256": sources, "native_checks": summary["checks"],
        "diagnostics": {
            "maximum_positive_q_a": data["metrics"]["maximum_positive_current_a"],
            "maximum_torque_nm": max(score["initial_torque_nm"], max(field["torque_nm"])),
            "counterfactual_current_delta_a": summary["voltage_replay"]["current_difference_a"],
            "counterfactual_flux_delta_wb": summary["voltage_replay"]["flux_difference_wb"],
            "initial_resistance_ohm": summary["initial_resistance_ohm"],
            "last_used_resistance_ohm": summary["last_resistance_used_ohm"],
        },
        "xfemm_sha256": digest, "controller_sha256": signature[-1],
        "run": {key: summary[key] for key in ("control_ticks", "gate_dwells", "thermal_steps",
                "xfemm_solves_nominal", "xfemm_solves_refined", "duration_s", "wall_time_s")},
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--kit", type=Path, default=DEFAULT_KIT)
    commands = parser.add_subparsers(dest="command", required=True)
    run = commands.add_parser("run", help="solve a static point, then the full coupled transient")
    run.add_argument("request", type=Path)
    run.add_argument("--xfemm", type=Path, required=True)
    score = commands.add_parser("score", help="independently score completed native output")
    score.add_argument("request", type=Path)
    score.add_argument("--run", type=Path, required=True)
    score.add_argument("--point", type=Path, required=True)
    replay = commands.add_parser("replay", help="re-score a known success or failure from raw logs")
    replay.add_argument("fixture", choices=("pass", "fail"))
    for cmd in (run, score, replay):
        cmd.add_argument("--output", required=True, type=Path, help="new experiment directory")
    args = parser.parse_args()
    kit = args.kit.resolve()
    if args.command == "replay":
        name = "late-39" if args.fixture == "pass" else "early-42"
        request_path = kit / f"requests/{name}.json"
    else:
        request_path = args.request
    request = json.loads(request_path.read_text())
    case = protocol(kit, request)
    out = args.output.resolve()
    out.mkdir(parents=True)
    write_json(out / "request.json", request)
    write_json(out / "input.json", case)
    if args.command == "run":
        solver = args.xfemm.resolve(strict=True)
        point, root = out / "point", out / "native"
        solve_point(kit / "model", solver, point, 0., REFERENCE_CURRENT)
        command = [sys.executable, str(Path(__file__).with_name("p7_live_field_loop.py")),
                   "--xfemm", str(solver), "--slotted-bundle", str(kit / "model"),
                   "--protocol", str(out / "input.json"), "--output", str(root),
                   "--controller", "c-f32", "--startup", "back-emf", "--field-substeps", "1"]
        print("Field point complete. Starting the switched-field transient.", flush=True)
        native = subprocess.run(command, env=os.environ | {"OPENBLAS_NUM_THREADS": "1"})
        if native.returncode not in (0, 1) or not (root / "summary.json").is_file() or (
                root / "failure.json").exists():
            raise RuntimeError(f"native run did not finish; see {root}")
    elif args.command == "score":
        point, root = args.point, args.run
    else:
        point, root = kit / "evidence/point", kit / "evidence/runs" / name
    result = score_result(kit, request, root, point)
    result["mode"] = args.command
    from p7_drive_html import drive_html

    drive_html(result, out / "result.html")
    pending = out / ".result.json.tmp"
    write_json(pending, result)
    pending.replace(out / "result.json")
    passed = result["score"]["passed"]
    print(f"{'PASS' if passed else 'FAIL'} {out / 'result.json'}")
    if args.command == "replay":
        return int(passed != (args.fixture == "pass"))
    return 0 if passed else 2


if __name__ == "__main__":
    raise SystemExit(main())

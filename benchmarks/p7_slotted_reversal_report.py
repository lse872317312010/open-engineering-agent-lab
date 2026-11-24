"""Solve a public SPMSM point and replay the switched-field loaded reversal evidence."""

import argparse
import hashlib
import json
import math
from pathlib import Path

import numpy as np
from check_p7_live_field_loop import check_run
from check_p7_live_field_sil import pwm_delay_voltage_error
from p7_export_parameter_curves import columns, load_csv
from p7_live_field_loop import write_json
from p7_live_slotted import (
    AGE_FIELD_SCALE,
    DEPTH_M,
    MODEL_FILE,
    MODELS,
    ORIGIN_DEG,
    POLE_PAIRS,
    SlottedXFEMM,
    checked,
    cross_check,
)
from p7_live_xfemm import FieldSample

from oeal.transforms import clarke, park

PROTOCOL = Path(__file__).with_name("p7-live-slotted-reversal.json")
EXTENSION_TICKS = 16
NOMINAL_GRID = "grid0-open"
FIGURES = ("field-start", "field-final", "field-final-refined")
AUDIT_ANGLES = (0., 1.)
AUDIT_EXCITATION = (0., -0.5196152422706632, 0.5196152422706632)


def sample_record(sample):
    return {
        "current_abc_a": sample.current_abc_a.tolist(), "flux_abc_wb": sample.flux_abc_wb.tolist(),
        "torque_nm": sample.torque_nm, "gap_r_t": float(sample.gap_b_t[0]),
        "gap_t_t": float(sample.gap_b_t[1]), "nodes": sample.nodes, "elements": sample.elements,
    }


def logged_sample(folder):
    output = (folder / "last-solver.log").read_text(encoding="utf-8")
    lines = [line.removeprefix("OEAL ") for line in output.splitlines()
             if line.startswith("OEAL ")]
    values = np.fromstring(lines[0], sep=" ") if len(lines) == 1 else np.empty(0)
    if values.shape != (12,) or not np.isfinite(values).all() or values[-1] != 1.:
        raise ValueError(f"invalid slotted native field log in {folder}")
    return FieldSample(values[:3], DEPTH_M * values[3:6], DEPTH_M * float(values[6]),
                       AGE_FIELD_SCALE * values[7:9], int(values[9]), int(values[10]))


def solve_point(bundle, xfemm, output, angle, current, grid=NOMINAL_GRID):
    if not np.isfinite([angle, *current]).all() or abs(sum(current)) > 1e-10:
        raise ValueError("the three-wire field point needs finite, balanced phase currents")
    output.mkdir(parents=True)
    solver = SlottedXFEMM(xfemm, output / "solver", bundle, grid)
    sample = solver.solve(current, math.radians(angle))
    solver.save_field(output / "field")
    result = dict(sample_record(sample), relative_mechanical_deg=angle, model_grid=grid,
                  model_sha256=MODELS[grid],
                  xfemm_sha256=hashlib.sha256(xfemm.read_bytes()).hexdigest())
    write_json(output / "point.json", result)
    return result


def angle_cases():
    for angle in AUDIT_ANGLES:
        for name, current in (("zero", (0., 0., 0.)), ("excited", AUDIT_EXCITATION)):
            yield angle, name, current, f"{angle:g}-deg-{name}"


def solve_angle_audit(bundle, xfemm, output, grid):
    for angle, _, current, name in angle_cases():
        sample = solve_point(bundle, xfemm, output / grid / name, angle, current, grid)
        print(f"{grid} {name}: {sample['torque_nm']:.9f} N m", flush=True)


def read_point(folder, grid, xfemm_digest):
    record = json.loads((folder / "point.json").read_text(encoding="utf-8"))
    sample = sample_record(logged_sample(folder / "field"))
    check_field_angle(folder / "field", math.radians(record["relative_mechanical_deg"]))
    if (any(record[key] != value for key, value in sample.items())
            or record["model_grid"] != grid or record["model_sha256"] != MODELS[grid]
            or record["xfemm_sha256"] != xfemm_digest):
        raise ValueError(f"the reported field point disagrees with its native capture in {folder}")
    return record


def check_field_angle(folder, theta):
    angle = ORIGIN_DEG + math.degrees(theta)
    script = (folder / "query.lua").read_text(encoding="utf-8")
    if f'mi_modifyboundprop("bc_ag2",10,{angle:.17g})' not in script:
        raise ValueError(f"the native angle differs from its declared setting in {folder}")


def evaluate_angle_audit(root, xfemm_digest):
    recordings = {}
    for grid in MODELS:
        for angle, state, current, name in angle_cases():
            record = read_point(root / grid / name, grid, xfemm_digest)
            if (record["relative_mechanical_deg"] != angle
                    or record["current_abc_a"] != list(current)):
                raise ValueError(f"unexpected excitation or position for {grid} {name}")
            recordings[angle, grid, state] = record["torque_nm"]
    values = []
    for angle in AUDIT_ANGLES:
        for grid in sorted(MODELS):
            zero = recordings[angle, grid, "zero"]
            excited = recordings[angle, grid, "excited"]
            values.append({"angle_deg": angle, "grid": grid, "zero_torque_nm": zero,
                           "excited_torque_nm": excited, "delta_torque_nm": excited - zero})
    maximum_mesh_difference = max(
        abs(recordings[angle, "grid0-open", label] - recordings[angle, "grid1-open", label])
        for angle, label, _, _ in angle_cases()
    )
    return {"excitation_abc_a": list(AUDIT_EXCITATION), "rows": values,
            "max_mesh_torque_difference_nm": maximum_mesh_difference}


def latched(schedule, ticks):
    edges, values = np.array(schedule).T
    return values[np.searchsorted(edges, ticks, side="right") - 1]


def verify_trace(case, summary, control, switch, thermal, reference, *, expected_reference=None):
    period = case["sample_period_s"]
    thermal_ticks = case["thermal_ticks"]
    samples = np.arange(case["control_ticks"])
    ticks = switch["tick"].astype(int)
    if expected_reference is None:
        valid_reference = np.array_equal(control["iq_reference_a"],
                                         latched(case["iq_schedule"], samples))
    else:
        valid_reference = np.allclose(control["iq_reference_a"], expected_reference,
                                      atol=1e-12, rtol=0.)
    if (not np.array_equal(control["tick"], samples) or not np.array_equal(switch["tick"], ticks)
            or not np.array_equal(np.unique(ticks), samples)
            or np.any(np.diff(ticks) < 0)
            or not np.allclose(control["start_s"], samples * period, atol=1e-14, rtol=0.)
            or not np.allclose(control["end_s"], (samples + 1) * period, atol=1e-14, rtol=0.)
            or not valid_reference
            or not np.array_equal(switch["load_nm"], latched(case["load_schedule"], ticks))):
        raise ValueError("current or load schedule differs from the frozen control clock")
    end_points = np.r_[np.flatnonzero(np.diff(ticks)), len(ticks) - 1]
    thermal_ends = control["end_s"][thermal_ticks - 1::thermal_ticks]
    if (not np.array_equal(control["iq_end_a"], switch["iq_a"][end_points])
            or not np.array_equal(control["end_s"], switch["end_s"][end_points])
            or len(switch) != summary["coupled_field_steps"]
            or not np.array_equal(thermal["time_s"], thermal_ends)):
        raise ValueError("control, switching and thermal records do not align")

    phases = np.column_stack([switch[f"i_{phase}_a"] for phase in "abc"])
    phase_flux = np.column_stack([switch[f"flux_{phase}_wb"] for phase in "abc"])
    flux_ab = [clarke(*row)[:2] for row in phase_flux]
    gates = np.column_stack([switch[f"gate_{phase}"] for phase in "abc"])
    voltages = [clarke(*row)[:2] for row in case["dc_bus_v"] * gates]
    alpha, beta, _ = clarke(*reference.flux_abc_wb)
    angle0 = math.atan2(beta, alpha)
    dq = [park(*clarke(*row)[:2], angle0 + POLE_PAIRS * angle)
          for row, angle in zip(phases, switch["theta_rad"], strict=True)]
    if (not np.isin(gates, [0., 1.]).all()
            or not np.allclose(voltages, np.column_stack((switch["v_alpha_v"], switch["v_beta_v"])),
                               atol=1e-13, rtol=0.)
            or not np.allclose(dq, np.column_stack((switch["id_a"], switch["iq_a"])),
                               atol=1e-13, rtol=0.)
            or not np.allclose(flux_ab, np.column_stack((switch["flux_alpha_wb"],
                                                         switch["flux_beta_wb"])),
                               atol=1e-14, rtol=0.)):
        raise ValueError("gate voltage, field flux or dq current could not be reconstructed")
    dwell = switch["dwell_s"]
    mean_voltage = np.column_stack([
        np.bincount(ticks, weights=dwell * switch[key], minlength=len(samples)) / period
        for key in ("v_alpha_v", "v_beta_v")
    ])
    theta = np.r_[case["initial_theta_mechanical_rad"], switch["theta_rad"][end_points[:-1]]]
    applied_dq = [park(*voltage, angle0 + POLE_PAIRS * rotor_angle)
                  for voltage, rotor_angle in zip(mean_voltage, theta, strict=True)]
    applied_d, applied_q = np.asarray(applied_dq).T.tolist()
    return float(np.max(np.abs(phases))), {"vd_v": applied_d, "vq_v": applied_q}


def metrics(case, summary, control, switch, thermal, snapshots, phase_peak):
    limits = case["reversal_acceptance"]
    delay_error = pwm_delay_voltage_error(case, summary, control, switch)
    reverse_tick, _ = case["iq_schedule"][-1]
    load_tick, load_nm = case["load_schedule"][-1]
    phase_q = control["iq_end_a"]
    q_errors = np.abs(phase_q[reverse_tick:] - control["iq_reference_a"][reverse_tick:])
    within = np.maximum.accumulate(q_errors[::-1])[::-1] <= limits["final_tracking_band_a"]
    samples_in_band = int(np.count_nonzero(within))
    negative = np.flatnonzero(phase_q[reverse_tick:] < 0.)
    t0 = control["start_s"][reverse_tick]
    load_rows = switch["tick"] >= load_tick
    before_load = float(switch["speed_rad_s"][np.flatnonzero(load_rows)[0] - 1])
    final = snapshots["field-final"]
    refined = snapshots["field-final-refined"]
    flux_delta = float(np.linalg.norm(final.flux_abc_wb - refined.flux_abc_wb)
                       / np.linalg.norm(refined.flux_abc_wb))
    torque_delta = abs(final.torque_nm - refined.torque_nm)
    if (phase_peak != summary["max_phase_current_a"] or float(phase_q[-1]) != summary["final_iq_a"]
            or not math.isclose(flux_delta, summary["final_mesh_flux_relative_difference"],
                                abs_tol=1e-15, rel_tol=0.)
            or not math.isclose(torque_delta, summary["final_mesh_torque_absolute_difference_nm"],
                                abs_tol=1e-15, rel_tol=0.)):
        raise ValueError("native field and sampled reports do not match the source logs")
    checks = {
        "runner_thresholds": summary["passed"],
        "pwm_command_delay": delay_error <= limits["pwm_delay_voltage_tolerance_v"],
        "phase_peak": phase_peak <= limits["phase_current_peak_a"],
        "negative_tracking_tail": samples_in_band >= limits["final_tracking_samples"],
        "mechanical_response_after_load": float(switch["speed_rad_s"][-1]) < before_load,
    }
    return {
        "checks": checks, "passed": all(checks.values()),
        "maximum_positive_current_a": float(max(phase_q)),
        "final_current_a": float(phase_q[-1]), "final_error_a": float(q_errors[-1]),
        "phase_peak_a": phase_peak, "negative_tracking_samples": samples_in_band,
        "negative_tracking_start_s": float(control["end_s"][-samples_in_band])
        if samples_in_band else None,
        "time_to_negative_q_s": float(control["end_s"][reverse_tick + negative[0]] - t0)
        if negative.size else None,
        "maximum_positive_torque_nm": float(max(switch["torque_nm"])),
        "final_torque_nm": final.torque_nm, "load_nm": load_nm,
        "speed_change_after_load_rad_s": float(switch["speed_rad_s"][-1] - before_load),
        "pwm_delay_error_v": delay_error, "final_mesh_flux_relative_difference": flux_delta,
        "final_mesh_torque_absolute_difference_nm": torque_delta,
        "total_copper_energy_j": float(sum(thermal["copper_j"])),
    }


def evaluate(directory, bundle, point, expected, *, field_substeps=1, reference_replay=None):
    case, summary, control, switch = check_run(directory, require_acceptance=False)
    provenance = json.loads((directory / "provenance.json").read_text(encoding="utf-8"))
    if (case != expected or summary["pole_pairs"] != POLE_PAIRS or summary["startup"] != "back-emf"
            or summary["pwm_carrier_hz"] != 1 / case["sample_period_s"]
            or summary["field_substeps_per_dwell"] != field_substeps):
        raise ValueError("expected the frozen public slotted back-EMF reversal trial")

    for grid, digest in MODELS.items():
        checked(bundle / grid / MODEL_FILE, digest)
    start = directory / "field-start"
    initial_theta = case["initial_theta_mechanical_rad"]
    check_field_angle(start, initial_theta)
    reference_folder = directory / "field-reference" if initial_theta else start
    check_field_angle(reference_folder, 0.)
    reference = logged_sample(reference_folder)
    if cross_check(bundle, reference) != summary["pyleecan_femm_cross_check"]:
        raise ValueError("the original native zero-current field cross-check could not be replayed")
    captures = {name: logged_sample(directory / name) for name in FIGURES}
    thermal = load_csv(directory / "thermal.csv")
    commands = reference_replay(case, control, switch) if reference_replay is not None else None
    phase_peak, applied_voltage = verify_trace(case, summary, control, switch, thermal, reference,
                                               expected_reference=commands)

    independent = read_point(point, NOMINAL_GRID, provenance["xfemm_binary_sha256"])
    return {
        "protocol": case, "summary": summary, "static_point": independent,
        "metrics": metrics(case, summary, control, switch, thermal, captures, phase_peak),
        "initial": sample_record(captures["field-start"]), "control": columns(control),
        "switching": columns(switch), "thermal": columns(thermal),
        "applied_voltage": applied_voltage,
    }


def compare_extension(base, extension):
    counts = {}
    for name in ("control", "switching", "thermal"):
        first, second = base[name], extension[name]
        rows = len(next(iter(first.values())))
        if first.keys() != second.keys() or any(first[key] != second[key][:rows] for key in first):
            raise ValueError(f"the appended window changed the original {name} records")
        counts[name] = rows
    return {
        "original_metrics": base["metrics"], "original_duration_s": base["summary"]["duration_s"],
        "matching_prefix_rows": counts,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    point = commands.add_parser("point")
    point.add_argument("--bundle", type=Path, required=True)
    point.add_argument("--xfemm", type=Path, required=True)
    point.add_argument("--output", type=Path, required=True)
    point.add_argument("--angle-deg", type=float, required=True)
    point.add_argument("--current-abc", type=float, nargs=3, required=True)
    point.add_argument("--grid", choices=tuple(MODELS), default=NOMINAL_GRID)
    audit = commands.add_parser("audit-angle")
    audit.add_argument("--bundle", type=Path, required=True)
    audit.add_argument("--xfemm", type=Path, required=True)
    audit.add_argument("--output", type=Path, required=True)
    audit.add_argument("--grid", choices=tuple(MODELS), required=True)
    extension = commands.add_parser("prepare-extension")
    extension.add_argument("--output", type=Path, required=True)
    report = commands.add_parser("evaluate")
    report.add_argument("run", type=Path)
    report.add_argument("--bundle", type=Path, required=True)
    report.add_argument("--point", type=Path, required=True)
    report.add_argument("--extension", type=Path)
    report.add_argument("--angle-audit", type=Path)
    report.add_argument("--web-output", type=Path)
    args = parser.parse_args()
    protocol = json.loads(PROTOCOL.read_text(encoding="utf-8"))
    extended = dict(protocol, control_ticks=EXTENSION_TICKS)
    if args.action == "point":
        result = solve_point(args.bundle, args.xfemm, args.output, args.angle_deg,
                             args.current_abc, args.grid)
    elif args.action == "audit-angle":
        solve_angle_audit(args.bundle, args.xfemm, args.output, args.grid)
        return
    elif args.action == "prepare-extension":
        write_json(args.output, extended)
        result = extended
    else:
        data = evaluate(args.run, args.bundle, args.point, protocol)
        if args.extension:
            amended = evaluate(args.extension, args.bundle, args.point, extended)
            amended["extension"] = compare_extension(data, amended)
            data = amended
        result = data["metrics"]
        if args.extension:
            result = {"extended_metrics": result, "comparison": data["extension"]}
        if args.angle_audit:
            data["angle_audit"] = evaluate_angle_audit(args.angle_audit,
                                                     data["static_point"]["xfemm_sha256"])
            result = {**result, "angle_audit": data["angle_audit"]}
        if args.web_output:
            args.web_output.write_text("window.slottedReversal = " +
                                       json.dumps(data, ensure_ascii=False, allow_nan=False,
                                                  separators=(",", ":")) + ";\n", encoding="utf-8")
    print(json.dumps(result, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()

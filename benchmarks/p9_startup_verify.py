"""Verify the SPMSM startup policies against the FE model, the fixed clock and v52 baselines."""

import argparse
import csv
import hashlib
import json
import math
from pathlib import Path

import numpy as np
from p9_target_verify import (
    BUS,
    DAMPING,
    INERTIA,
    PERIOD,
    REFINEMENT,
    TABLE_SHA,
    TRIP,
    R,
    check,
    field_reader,
    stationary,
)
from p9_v52_startup_baselines import verify_baselines

CASES = {
    "nominal": (0, 0.042, 1),
    "holdout": (2.35, 0.061, 1),
    "mirror": (-2.35, -0.061, -1),
    "blind_positive": (4.65, 0.053, 1),
    "blind_negative": (-4.65, -0.053, -1),
}
ARMS = ("native_foc", "target_gain", "guard_only", "alignment_only", "alignment_guard")
VECTOR_TARGET = 0.54
ROOT = Path(__file__).resolve().parent


def wrap_deg(rad):
    return np.rad2deg(np.arctan2(np.sin(rad), np.cos(rad)))


def score(w, ref):
    if len(w) != len(ref):
        raise ValueError("unmatched speed and reference clocks")
    if not len(w):
        return None
    error = w - ref
    return float(np.sqrt(np.mean(error**2)))


def numeric_series(rows, name, *, diagnostic=False):
    selected = rows[1:] if diagnostic else rows
    a = np.array([float(row[name]) for row in selected])
    if not np.isfinite(a).all():
        raise ValueError(f"nonfinite {name}")
    return a


def audit_physics(rows, case, arm, rec, zero, field, *, coarse):
    columns = (
        "tick t_s speed_ref_rad_s speed_rad_s theta_rad id_a iq_a torque_nm load_nm flux_alpha_wb "
        "flux_beta_wb v_alpha_v v_beta_v flux_residual_wb speed_residual_rad_s"
    ).split()
    data = {key: numeric_series(rows, key) for key in columns}
    a0, load, direction = CASES[case]
    t = data["t_s"]
    ticks, n = np.arange(len(t)), len(t) - 1
    check("tick", data["tick"], ticks, 0)
    check("external clock", t, ticks * PERIOD)
    check(
        "external speed reference",
        data["speed_ref_rad_s"],
        direction * 2 * np.minimum(t / 0.015, 1),
    )
    check("signed load", data["load_nm"], np.where(ticks > 150, load, 0))
    i = np.column_stack([numeric_series(rows, f"i_{p}_a") for p in "abc"])
    new = np.column_stack([numeric_series(rows, f"requested_duty_{p}") for p in "abc"])
    applied = np.column_stack([numeric_series(rows, f"applied_duty_{p}") for p in "abc"])
    if np.any(new < 0) or np.any(new > 1):
        raise ValueError("invalid requested duty")
    check("initial neutral bridge", applied[0], 0.5)
    check("initial neutral command", new[0], 0.5)
    check("physical duty delay", applied[1:], new[:-1])
    u = stationary(BUS * applied)
    check("phase-to-neutral bridge", data["v_alpha_v"] + 1j * data["v_beta_v"], u)
    c, w, theta = stationary(i), data["speed_rad_s"], data["theta_rad"]
    check("initial speed", w[0], 0)
    check("initial phase current", i[0], 0)
    check("initial rotor angle", theta[0], math.radians(a0))
    check("three-wire current", i.sum(axis=1), 0)
    phi = zero + 4 * theta
    dq = c * np.exp(-1j * phi)
    check("FE rotor frame", dq, data["id_a"] + 1j * data["iq_a"])
    flux, torque = field(theta, dq.real, dq.imag)
    flux_peak = check("FE flux", flux, data["flux_alpha_wb"] + 1j * data["flux_beta_wb"])
    torque_peak = check("FE torque", torque, data["torque_nm"])
    check("FE solver flux residual", data["flux_residual_wb"], 0, 2e-10)
    check("FE solver mechanical residual", data["speed_residual_rad_s"], 0, 3e-7)
    balance = None
    if coarse:
        faraday = np.diff(flux) - PERIOD * (u[1:] - 0.5 * R * (c[1:] + c[:-1]))
        shaft = np.diff(w) - PERIOD / INERTIA * (
            (torque[1:] + torque[:-1]) / 2 - data["load_nm"][1:] - DAMPING * (w[1:] + w[:-1]) / 2
        )
        balance = {
            "faraday_peak_wb": check(
                "stationary Faraday", np.r_[faraday.real, faraday.imag], 0, 2e-10
            ),
            "shaft_peak_rad_s": check("shaft momentum", shaft, 0, 3e-7),
            "integrated_angle_peak_rad": check(
                "shaft angle", np.diff(theta), PERIOD * (w[1:] + w[:-1]) / 2
            ),
        }
    if arm != "native_foc" and n:
        observer_v = numeric_series(
            rows, "observer_u_alpha_v", diagnostic=True
        ) + 1j * numeric_series(rows, "observer_u_beta_v", diagnostic=True)
        check("observer uses accepted commands", observer_v, 0.5 * (u[1:] + u[:-1]))
        check(
            "observer starts from physical-independent angle", float(rows[1]["theta_s_elec_rad"]), 0
        )
    phase = np.max(abs(i), axis=1)
    trips = np.flatnonzero(phase >= TRIP)
    if rec["completed_steps"] != n or n > 600:
        raise ValueError("incorrect terminal count")
    if rec["status"] == "sampled_overcurrent":
        if trips.tolist() != [n]:
            raise ValueError("first threshold crossing and stop disagree")
        check("trigger time", rec["event"]["detected_ms"], t[n] * 1000)
        check("trigger current", rec["event"]["phase_current_abc_a"], i[n])
    elif rec["status"] == "completed":
        if n != 600 or trips.size or rec["event"] is not None:
            raise ValueError("incorrectly claimed full run")
    elif rec["status"] == "field_domain_stop":
        event = rec["event"]
        if (
            event["command_tick"] != n
            or trips.size
            or not (
                abs(event["trial_id_a"]) > 0.6 + 1e-12 or abs(event["trial_iq_a"]) > 1.5 + 1e-12
            )
        ):
            raise ValueError("bad excluded Newton trial")
    else:
        raise ValueError("unknown trial termination")
    check("stop time", rec["stop_ms"], t[n] * 1000)
    ref = data["speed_ref_rad_s"]
    rmse = score(w[1:], ref[1:])
    check("speed error", rec["metrics"]["speed_rmse_rad_s"], rmse)
    report = {
        "status": rec["status"],
        "stop_ms": float(t[n] * 1000),
        "speed_rmse_on_available_endpoints_rad_s": rmse,
        "completed_30ms": n == 600,
        "speed_rmse_30ms_rad_s": rmse if n == 600 else None,
        "peak_phase_current_a": float(max(phase)),
        "trip_threshold_a": TRIP,
        "maximum_current_vector_a": float(max(abs(c))),
        "load_step_experienced": n > 150,
        "full_final_5ms_within_0p2_rad_s": bool(
            n == 600 and np.all(abs(w[501:] - ref[501:]) <= 0.2)
        ),
        "last_speed_err_rad_s": float(w[n] - ref[n]),
        "independent_flux_peak_wb": flux_peak,
        "independent_torque_peak_nm": torque_peak,
        "coarse_balances": balance,
    }
    return data, report, c, u, stationary(BUS * new)


def alignment_outcome(ticks, phi_rad):
    angle = wrap_deg(phi_rad)

    def at(tick):
        hit = np.flatnonzero(ticks == tick)
        return float(angle[hit[0]]) if hit.size else None

    initial, handover = at(0), at(120)
    return {
        "initial_deg": initial,
        "after_2ms_deg": at(40),
        "after_4ms_deg": at(80),
        "handover_6ms_deg": handover,
        "abs_error_reduced_at_handover": abs(handover) < abs(initial)
        if handover is not None
        else None,
        "inside_5deg_at_handover": abs(handover) <= 5 if handover is not None else None,
    }


def two_tick_prediction(current, u_applied, candidate, issued):
    # At k the measured state is known. The completed interval used u_applied[k];
    # the incoming interval already has the queued command u_applied[k+1].
    decay = math.exp(-R * PERIOD / 0.00135)
    gain = -math.expm1(-R * PERIOD / 0.00135) / R
    disturbance = np.zeros(len(candidate), dtype=complex)
    if len(candidate) > 1:
        disturbance[1:] = u_applied[1:-1] - (current[1:-1] - decay * current[:-2]) / gain
    pending = decay * current[:-1] + gain * (u_applied[1:] - disturbance)
    raw = decay * pending + gain * (candidate - disturbance)
    final = decay * pending + gain * (issued - disturbance)
    return disturbance, pending, raw, final


def feasible_voltage(v):
    axes = np.exp(-2j * np.pi * np.arange(3) / 3)
    phases = (v[:, None] * axes).real
    offset = (phases.max(axis=1) + phases.min(axis=1)) / 2
    return stationary(np.clip(phases - offset[:, None] + 0.5 * BUS, 0, BUS))


def audit_policy(rows, arm, data, rec, current, u, command):
    def diag(key):
        return numeric_series(rows, key, diagnostic=True)

    def voltage(prefix):
        return diag(prefix + "_alpha_v") + 1j * diag(prefix + "_beta_v")

    t = data["t_s"][:-1]
    aligned = arm in ("alignment_only", "alignment_guard")
    guarded = arm in ("guard_only", "alignment_guard")
    x = np.clip((t - 0.004) / 0.002, 0, 1)
    blend = x**2 * (3 - 2 * x) if aligned else np.ones(len(t))
    target = (
        np.where(t < 0.006, 0.25 * np.minimum(t / 0.002, 1), 0) if aligned else np.zeros(len(t))
    )
    check("alignment ramp", diag("align_iref_a"), target)
    check("handover clock", diag("startup_blend"), blend)
    check(
        "internal speed reference",
        diag("internal_speed_ref_rad_s"),
        blend * data["speed_ref_rad_s"][:-1],
    )
    raw_v, candidate, issued = voltage("v_vhz"), voltage("v_candidate"), voltage("v_issued")
    check("issued voltage vs actual queued duty", issued, command[1:])
    e, pending, raw, final = two_tick_prediction(current, u, candidate, issued)
    check("causal disturbance", voltage("disturbance"), e)
    for name, predicted in (("pending", pending), ("raw", raw), ("issued", final)):
        check("two-tick predictor", diag("predicted_" + name + "_current_a"), abs(predicted))
    decay = math.exp(-R * PERIOD / 0.00135)
    gain = -math.expm1(-R * PERIOD / 0.00135) / R
    align_step = -math.expm1(-PERIOD / 0.001)
    desired = pending + align_step * (target - pending)
    align_v = e + (desired - decay * pending) / gain
    proposal = np.where(blend < 1, feasible_voltage((1 - blend) * align_v + blend * raw_v), raw_v)
    check("open-loop alignment voltage", candidate, proposal)
    active = np.asarray(guarded & (abs(raw) > VECTOR_TARGET))
    aimed = raw.copy()
    aimed[active] *= VECTOR_TARGET / abs(raw[active])
    guarded_v = feasible_voltage(e + (aimed - decay * pending) / gain)
    check("issued corrected voltage", np.where(active, guarded_v, candidate), issued)
    check("guard indication", diag("guard_active"), active.astype(float), 0)
    check("guard threshold", diag("guard_limit_a"), VECTOR_TARGET)
    infeasible = active & (abs(final) > VECTOR_TARGET + 1e-9)
    check("guard infeasibility", diag("guard_infeasible"), infeasible.astype(float), 0)
    counts = rec["policy_metrics"]
    for label, tally in (
        ("guard_active_ticks", active.sum()),
        ("guard_executed_ticks", active[:-1].sum()),
        ("guard_infeasible_ticks", infeasible.sum()),
    ):
        check(label, counts[label], tally, 0)

    # A command taken at k appears in endpoint row k+1 and first drives the
    # physical current at row k+2. Exclude the final still-queued prediction.
    actual = abs(current)
    matched = abs(final[:-1])
    excess = np.flatnonzero(actual > VECTOR_TARGET + 1e-9)
    return {
        "issued_interventions": int(active.sum()),
        "applied_interventions": int(active[:-1].sum()),
        "infeasible_predictions": int(infeasible.sum()),
        "phase_trip_a": TRIP,
        "vector_target_a": VECTOR_TARGET,
        "comparison_eps_a": 1e-9,
        "actual_vector_peak_a": float(max(actual)),
        "actual_vector_above_target_samples": int(excess.size),
        "first_actual_vector_above_target_ms": float(data["t_s"][excess[0]] * 1000)
        if excess.size
        else None,
        "predicted_issued_vector_peak_a": float(max(abs(final))) if len(final) else None,
        "two_tick_prediction_rmse_a": score(matched, actual[2:]),
        "two_tick_prediction_peak_abs_a": float(max(abs(matched - actual[2:])))
        if len(matched)
        else None,
    }


def verify_run(directory, manifest, zero, field, substeps):
    report = json.loads((directory / "report.json").read_bytes())
    if report["schema"] != "oeal.p9.target-startup.v1" or report["cycle_table_sha256"] != TABLE_SHA:
        raise ValueError("wrong run or field table")
    for key, expected in (
        ("sample_s", PERIOD),
        ("horizon_ms", 30),
        ("absolute_clock", True),
        ("load_step_ms", 7.5),
        ("ramp_end_ms", 15),
        ("integration_substeps", substeps),
        ("phase_trip_a", TRIP),
        ("tracking_band_rad_s", 0.2),
        ("tracking_tail_ms", 5),
    ):
        check(key, float(report[key]), float(expected))
    if [c["key"] for c in report["cases"]] != list(CASES):
        raise ValueError("unexpected operating point list")
    anchors = verify_baselines(directory, manifest, substeps)
    signals, grades = {}, {}
    for case in report["cases"]:
        name = case["key"]
        check("signed case", [case["angle_deg"], case["load_nm"], case["direction"]], CASES[name])
        if set(case["controllers"]) != set(ARMS):
            raise ValueError("incomplete case")
        if bool(case["blind"]) != name.startswith("blind_"):
            raise ValueError("incorrect held-out classification")
        signals[name], grades[name] = {}, {}
        for arm, rec in case["controllers"].items():
            path = directory / name / (arm + ".tsv")
            if (
                rec["trace_path"] != path.relative_to(directory).as_posix()
                or hashlib.sha256(path.read_bytes()).hexdigest() != rec["trace_sha256"]
            ):
                raise ValueError("trace integrity mismatch")
            with path.open() as source:
                rows = list(csv.DictReader(source, delimiter="\t"))
            data, grade, i, u, command = audit_physics(
                rows, name, arm, rec, zero, field, coarse=substeps == 1
            )
            grade["shaft_alignment"] = alignment_outcome(data["tick"], zero + 4 * data["theta_rad"])
            if arm not in ("native_foc", "target_gain"):
                grade["policy"] = audit_policy(rows, arm, data, rec, i, u, command)
            tracking = rec["tracking"]
            n = len(rows) - 1
            expected = (
                ("within_band" if grade["full_final_5ms_within_0p2_rad_s"] else "outside_band")
                if n == 600
                else "censored"
            )
            if tracking["status"] != expected:
                raise ValueError("claimed speed tracking outcome differs from samples")
            check("tracking tail count", tracking["tail_samples"], 100 if n == 600 else 0)
            check(
                "tracking error",
                tracking["terminal_signed_error_rad_s"],
                grade["last_speed_err_rad_s"],
            )
            signals[name][arm], grades[name][arm] = data, grade
        common = min(len(d["tick"]) - 1 for d in signals[name].values())
        check("common clock", case["common_steps"], common)
        for arm, d in signals[name].items():
            window = slice(1, common + 1)
            rms = score(d["speed_rad_s"][window], d["speed_ref_rad_s"][window])
            check(
                "common RMSE", case["controllers"][arm]["common_metrics"]["speed_rmse_rad_s"], rms
            )
            grades[name][arm]["common_samples"] = common
            grades[name][arm]["common_speed_rmse_rad_s"] = rms
    return signals, grades, anchors


def audit(table, primary, refined, baseline_manifest):
    zero, field = field_reader(table)
    coarse, metrics, anchors = verify_run(primary, baseline_manifest, zero, field, 1)
    fine, fine_metrics, fine_anchors = verify_run(refined, baseline_manifest, zero, field, 2)
    convergence = {}
    for name in CASES:
        convergence[name] = {}
        for arm in ARMS:
            a, b = coarse[name][arm], fine[name][arm]
            n = min(len(a["tick"]), len(b["tick"]))
            maximum = {key: float(max(abs(a[key][:n] - b[key][:n]))) for key in REFINEMENT}
            same_event = metrics[name][arm]["status"] == fine_metrics[name][arm]["status"]
            same_tick = len(a["tick"]) == len(b["tick"])
            convergence[name][arm] = {
                "max_abs_difference": maximum,
                "same_stop_reason": same_event,
                "same_stop_tick": same_tick,
                "within_limits": bool(
                    same_event and same_tick and all(maximum[k] <= v for k, v in REFINEMENT.items())
                ),
            }
    return {
        "schema": "oeal.p9.startup-verification.v1",
        "table_sha256": TABLE_SHA,
        "frozen_v52_trace_sha256": {"primary": anchors, "refined": fine_anchors},
        "physical_shaft_angle_target_electrical_deg": 0,
        "handover_alignment_tolerance_deg": 5,
        "numeric_refinement_limits": REFINEMENT,
        "primary": metrics,
        "refined": fine_metrics,
        "refinement": convergence,
        "all_within_refinement_limits": all(
            item["within_limits"] for group in convergence.values() for item in group.values()
        ),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for opt in ("table", "primary", "refined", "output"):
        parser.add_argument("--" + opt, type=Path, required=True)
    parser.add_argument(
        "--baseline-manifest", type=Path, default=ROOT / "assets/p9-v52-startup-baselines.json"
    )
    args = parser.parse_args()
    summary = audit(args.table, args.primary, args.refined, args.baseline_manifest)
    args.output.write_text(json.dumps(summary, indent=2, allow_nan=False) + "\n")
    if not summary["all_within_refinement_limits"]:
        raise SystemExit("Numerical refinement failed; see output")

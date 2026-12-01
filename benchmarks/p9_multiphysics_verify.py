"""Independently reconstruct the switched DC and electrothermal budgets from physical states."""

import argparse
import csv
import hashlib
import json
import math
from pathlib import Path

import numpy as np
from p9_target_verify import (
    PERIOD,
    REFINEMENT,
    TABLE_SHA,
    TRIP,
    field_reader,
    stationary,
)

SOURCE_V = 10.8
SOURCE_R = 1.0
CAP = 80e-6
C_W, C_CASE = 60.0, 200.0
R_W_CASE, R_CASE_AIR = 0.8, 2.0
AMBIENT = 25.0
R25, ALPHA = 0.3, 0.00393
LIMITS = {**REFINEMENT, "bus_v": 0.005, "winding_c": 0.002}
CASES = {"nominal": (0.0, 0.042), "blind_positive": (4.65, 0.053)}
ARMS = ("target_gain", "alignment_guard")
TEMPERATURES = (25, 65)


def dc_terms(v0, v1, i0, i1, gates, dt):
    """Positive bridge energy flows from the DC bus into the switched AC port."""
    mid = (v0 + v1) / 2
    source_a = np.maximum(0.0, (SOURCE_V - mid) / SOURCE_R)
    bridge_a = np.sum(gates * (i0 + i1) / 2, axis=1)
    source = dt * SOURCE_V * source_a
    resistor = dt * SOURCE_R * source_a**2
    bridge = dt * mid * bridge_a
    # The difference-of-squares factorization also resolves very small store increments.
    cap = CAP * mid * (v1 - v0)
    return {
        "source_j": source,
        "source_resistor_j": resistor,
        "bridge_j": bridge,
        "capacitor_j": cap,
        "balance_j": source - resistor - bridge - cap,
        "bridge_a": bridge_a,
        "source_a": source_a,
        "midpoint_v": mid,
    }


def heat_terms(w0, w1, c0, c1, i0, i1, dt, frozen_r=None):
    """Primitive two-node energy flows, positive from winding to case and case to air."""
    winding, case = (w0 + w1) / 2, (c0 + c1) / 2
    resistance = R25 * (1 + ALPHA * (winding - AMBIENT))
    if frozen_r is not None:
        resistance = np.full_like(winding, frozen_r)
    q = dt * resistance * (np.sum(i0**2, axis=1) + np.sum(i1**2, axis=1)) / 2
    q_linear = dt * resistance * np.sum(i0**2 + i0 * i1 + i1**2, axis=1) / 3
    to_case = dt * (winding - case) / R_W_CASE
    to_ambient = dt * (case - AMBIENT) / R_CASE_AIR
    winding_storage, case_storage = C_W * (w1 - w0), C_CASE * (c1 - c0)
    return {
        "resistance_ohm": resistance,
        "copper_j": q,
        "linear_current_copper_j": q_linear,
        "winding_case_j": to_case,
        "ambient_j": to_ambient,
        "winding_storage_j": winding_storage,
        "case_storage_j": case_storage,
        "winding_residual_j": q - to_case - winding_storage,
        "case_residual_j": to_case - to_ambient - case_storage,
    }


def total(v):
    return float(math.fsum(v))


def peak(v):
    return float(np.max(np.abs(v))) if len(v) else 0.0


def check(name, actual, expected, tol=1e-11):
    a = np.asarray(actual)
    b = np.asarray(expected)
    if not np.all(np.isfinite(a)) or not np.all(np.isfinite(b)):
        raise ValueError(f"nonfinite {name}")
    diff = a - b
    magnitude = float(np.max(np.abs(diff))) if diff.size else 0.0
    if magnitude > tol:
        raise ValueError(f"{name} discrepancy {magnitude:.6g} exceeds {tol:g}")
    return magnitude


def read_trace(path, fingerprint):
    if hashlib.sha256(path.read_bytes()).hexdigest() != fingerprint:
        raise ValueError(f"unexpected trace fingerprint: {path}")
    with path.open() as stream:
        reader = csv.DictReader(stream, delimiter="\t")
        rows = list(reader)
    if not rows:
        raise ValueError("empty trace")
    return rows


def series(rows, name):
    x = np.asarray([float(row[name]) for row in rows])
    if not np.isfinite(x).all():
        raise ValueError(f"nonfinite column {name}")
    return x


def first_time_ms(t, mask):
    indices = np.flatnonzero(mask)
    return float(t[indices[0]] * 1000) if indices.size else None


def audit_trial(folder, rec, zero, field, substeps):
    case, arm, temp = rec["case"], rec["arm"], rec["initial_c"]
    suffix = rec["ablation"]
    name = arm + ("-cold" if temp == 25 else "-hot") + ("-" + suffix if suffix else "")
    wpath, epath = folder / case / (name + ".tsv"), folder / case / (name + "-edges.tsv")
    if (
        rec["trace_path"] != wpath.relative_to(folder).as_posix()
        or rec["edges_path"] != epath.relative_to(folder).as_posix()
    ):
        raise ValueError("trace identity mismatch")
    wave = read_trace(wpath, rec["trace_sha256"])
    edges = read_trace(epath, rec["edges_sha256"])
    # There is one start state plus one row for each completed 50 µs control interval.
    n = len(wave) - 1
    tick = np.arange(n + 1)
    data = {
        k: series(wave, k)
        for k in (
            "tick t_s speed_rad_s speed_ref_rad_s theta_rad id_a iq_a torque_nm flux_alpha_wb "
            "flux_beta_wb bus_v controller_bus_v winding_c case_c resistance_ohm load_nm copper_j "
            "cooling_j source_j bridge_j"
        ).split()
    }
    check("digital clock", data["t_s"], tick * PERIOD)
    check("tick numbers", data["tick"], tick, 0)
    check("frozen load", data["load_nm"], np.where(tick > 150, CASES[case][1], 0))
    check("frozen speed command", data["speed_ref_rad_s"], 2 * np.minimum(data["t_s"] / 0.015, 1))
    check("initial mechanical angle", data["theta_rad"][0], np.deg2rad(CASES[case][0]))
    check("initial speed", data["speed_rad_s"][0], 0)
    check("fixed controller R", rec["controller_config"]["resistance_ohm"], 0.34716)
    dt = series(edges, "end_s") - series(edges, "start_s")
    t0, t1, k = series(edges, "start_s"), series(edges, "end_s"), series(edges, "tick").astype(int)
    if np.any(dt <= 0) or k[0] != 0 or np.any(np.diff(k) < 0) or np.any(np.diff(k) > 1):
        raise ValueError("nonpositive or unsorted switching intervals")
    check("edge continuity", t0, np.r_[0.0, t1[:-1]])
    starts = np.r_[0, np.flatnonzero(np.diff(k)) + 1]
    ends = np.r_[starts[1:] - 1, len(k) - 1]
    check("edge group start", t0[starts], np.arange(len(starts)) * PERIOD)
    if len(starts) != n and not (rec["status"] == "field_domain_stop" and len(starts) == n + 1):
        raise ValueError("unexplained partial switching interval")
    ends = ends[:n]
    check("end of each complete tick", t1[ends], tick[1:] * PERIOD)
    gates = np.array([[int(x) for x in r["gate_abc"]] for r in edges])
    if gates.shape != (len(k), 3) or not np.all((gates == 0) | (gates == 1)):
        raise ValueError("invalid two-level gate")
    if substeps == 2:
        if len(dt) % 2 or not np.array_equal(gates[::2], gates[1::2]):
            raise ValueError("unexpected half-dwell subdivision")
        check("matching substep widths", dt[::2], dt[1::2], 1e-13)
    startpoints = [
        ("bus_start_v", "bus_v", SOURCE_V),
        ("winding_start_c", "winding_c", temp),
        ("case_start_c", "case_c", AMBIENT),
    ]
    states = {}
    for name0, name1, initial in startpoints:
        v0, v1 = series(edges, name0), series(edges, name1)
        check(name0 + " continuity", v0, np.r_[initial, v1[:-1]])
        check(name1 + " sampled state", data[name1], np.r_[initial, v1[ends]])
        states[name1] = (v0, v1)
    i1 = np.column_stack([series(edges, f"i{p}_a") for p in "abc"])
    i0 = np.vstack([np.zeros(3), i1[:-1]])
    check("three-wire winding", i1.sum(axis=1), 0)
    wi = np.column_stack([series(wave, f"i_{p}_a") for p in "abc"])
    check("sampled phases", wi, np.vstack([np.zeros(3), i1[ends]]))
    requested = np.column_stack([series(wave, f"requested_duty_{p}") for p in "abc"])
    applied = np.column_stack([series(wave, f"applied_duty_{p}") for p in "abc"])
    if np.any((requested < 0) | (requested > 1)):
        raise ValueError("invalid duty command")
    check("startup neutral request", requested[0], 0.5)
    check("startup neutral output", applied[0], 0.5)
    check("one-tick actuation delay", applied[1:], requested[:-1])

    def per_tick(x):
        return np.add.reduceat(x, starts, axis=0)[:n]

    realized = per_tick(dt[:, None] * gates) / PERIOD
    check("12-bit carrier high time", realized, np.rint(applied[1:] * 4096) / 4096, 2e-11)
    check(
        "sampled controller voltage",
        data["controller_bus_v"],
        SOURCE_V if suffix == "fixed_bus_reading" else np.r_[SOURCE_V, data["bus_v"][:-1]],
    )
    control_u = stationary(requested * data["controller_bus_v"][:, None])
    # The upstream PWM observer filters past issued commands calculated with each sampled bus.
    estimate = series(wave[1:], "observer_u_alpha_v") + 1j * series(wave[1:], "observer_u_beta_v")
    check("causal observer voltage", estimate, 0.5 * (control_u[:-1] + np.r_[0j, control_u[:-2]]))
    v0, v1 = states["bus_v"]
    w0, w1 = states["winding_c"]
    c0, c1 = states["case_c"]
    if np.any(v1 <= 0):
        raise ValueError("nonpositive DC link")
    dc = dc_terms(v0, v1, i0, i1, gates, dt)
    frozen_r = R25 * (1 + ALPHA * (temp - AMBIENT)) if suffix == "freeze_resistance" else None
    heat = heat_terms(w0, w1, c0, c1, i0, i1, dt, frozen_r)
    check("bus midpoint", series(edges, "bus_mid_v"), dc["midpoint_v"])
    check("source current", series(edges, "source_a"), dc["source_a"])
    check("bridge current", series(edges, "bridge_a"), dc["bridge_a"])
    check(
        "capacitor charge balance", CAP * (v1 - v0), dt * (dc["source_a"] - dc["bridge_a"]), 1e-13
    )
    check("winding midpoint", series(edges, "winding_mid_c"), (w1 + w0) / 2)
    check("case midpoint", series(edges, "case_mid_c"), (c1 + c0) / 2)
    check("actual winding resistance", series(edges, "resistance_ohm"), heat["resistance_ohm"])
    check(
        "sampled winding resistance",
        data["resistance_ohm"],
        frozen_r if frozen_r is not None else R25 * (1 + ALPHA * (data["winding_c"] - AMBIENT)),
    )
    for logged, computed in (
        ("copper_w", "copper_j"),
        ("cooling_w", "ambient_j"),
        ("winding_to_case_w", "winding_case_j"),
    ):
        check(logged, series(edges, logged) * dt, heat[computed], 1e-12)
    u = stationary(gates * dc["midpoint_v"][:, None])
    check(
        "switched pole to alpha-beta voltage",
        series(edges, "v_alpha_v") + 1j * series(edges, "v_beta_v"),
        u,
        2.1e-10,
    )
    check(
        "sampled volt-seconds",
        series(wave, "v_alpha_v")[1:] + 1j * series(wave, "v_beta_v")[1:],
        per_tick(dt * u) / PERIOD,
        3e-10,
    )
    # Power conversion factor 3/2 uses the amplitude-invariant Clarke transform.
    i_mid = stationary((i0 + i1) / 2)
    check("DC to three-phase power identity", dc["bridge_j"], 1.5 * (u * i_mid.conj()).real * dt)
    ic = stationary(wi)
    frame = zero + 4 * data["theta_rad"]
    dq = ic * np.exp(-1j * frame)
    check("FE frame", dq, data["id_a"] + 1j * data["iq_a"])
    flux, torque = field(data["theta_rad"], dq.real, dq.imag)
    field_residual = check(
        "native sampled FE flux", flux, data["flux_alpha_wb"] + 1j * data["flux_beta_wb"]
    )
    check("native sampled FE torque", torque, data["torque_nm"])
    induction = np.diff(flux) - per_tick(dt * (u - heat["resistance_ohm"] * i_mid))
    # The field solver accepts 2e-10 Wb per component per nonlinear step. Sum
    # those formal limits across all substeps within each complete control tick.
    if np.any(
        np.maximum(abs(induction.real), abs(induction.imag)) > per_tick(np.ones(len(dt))) * 2.01e-10
    ):
        raise ValueError("integrated motor flux balance does not close")
    independent = {
        "source_j": dc["source_j"],
        "source_r_j": dc["source_resistor_j"],
        "bridge_j": dc["bridge_j"],
        "capacitor_j": dc["capacitor_j"],
        "copper_j": heat["copper_j"],
        "cooling_j": heat["ambient_j"],
        "winding_storage_j": heat["winding_storage_j"],
        "case_storage_j": heat["case_storage_j"],
        "dc_balance_j": dc["balance_j"],
        "thermal_balance_j": heat["winding_residual_j"] + heat["case_residual_j"],
    }
    independent_totals = {}
    for key, increments in independent.items():
        accumulated = np.cumsum(increments)
        check("edge independent ledger " + key, series(edges, key), accumulated, 2e-9)
        check(
            "wave independent ledger " + key, series(wave, key), np.r_[0, accumulated[ends]], 2e-9
        )
        independent_totals[key] = total(increments)
    for power, energy in (
        ("source_power_w", "source_j"),
        ("bridge_power_w", "bridge_j"),
        ("copper_power_w", "copper_j"),
        ("cooling_power_w", "cooling_j"),
    ):
        check(
            "whole-tick " + power,
            series(wave[1:], power) * PERIOD,
            per_tick(independent[energy]),
            2e-11,
        )
    check("source KCL over every edge", np.cumsum(dc["balance_j"]), 0, 1e-8)
    check("winding accumulated heat", np.cumsum(heat["winding_residual_j"]), 0, 1e-8)
    check("case accumulated heat", np.cumsum(heat["case_residual_j"]), 0, 1e-8)
    edge_peak = np.max(abs(i1), axis=1)
    sample_peak = np.max(abs(wi), axis=1)
    first_edge = first_time_ms(t1, edge_peak >= TRIP)
    first_sample = first_time_ms(data["t_s"], sample_peak >= TRIP)
    if rec["completed_steps"] != n or not 0 <= n <= 600:
        raise ValueError("unexpected control endpoint count")
    if rec["status"] == "sampled_overcurrent":
        if np.flatnonzero(sample_peak >= TRIP).tolist() != [n]:
            raise ValueError("incorrect sampled protection latch")
        check("sampled detection time", rec["event"]["detected_ms"], first_sample)
    elif rec["status"] == "completed":
        if n != 600 or first_sample is not None:
            raise ValueError("sampled overcurrent or horizon mismatch")
    elif rec["status"] != "field_domain_stop" or first_sample is not None:
        raise ValueError("unexpected gate stop")
    s = rec["bridge_summary"]
    check("edge count", s["substep_count"], len(dt))
    check("edge peak", s["edge_peak_a"], max(edge_peak))
    if (s["first_edge_ge_trip_s"] is None) != (first_edge is None):
        raise ValueError("wrong intra-tick trip crossing")
    if first_edge is not None:
        check("first edge threshold", s["first_edge_ge_trip_s"] * 1000, first_edge)
    high = v1 > 16.0
    report = {
        "status": rec["status"],
        "completed_steps": n,
        "stop_ms": float(data["t_s"][-1] * 1000),
        "committed_substeps": len(dt),
        "last_committed_edge_ms": float(t1[-1] * 1000),
        "physical_bus_range_v": [float(min(v0.min(), v1.min())), float(max(v0.max(), v1.max()))],
        "bus_marker_v": 16.0,
        "first_bus_over_marker_endpoint_ms": first_time_ms(t1, high),
        "first_bus_over_marker_control_ms": first_time_ms(data["t_s"], data["bus_v"] > 16),
        "bus_over_marker_substep_count": int(high.sum()),
        "right_endpoint_bus_over_marker_duration_ms": total(dt[high]) * 1000,
        "phase_peak_edge_a": float(max(edge_peak)),
        "phase_peak_sample_a": float(max(sample_peak)),
        "first_phase_ge_trip_edge_ms": first_edge,
        "first_phase_ge_trip_sample_ms": first_sample,
        "initial_winding_c": float(temp),
        "final_winding_c": float(w1[-1]),
        "final_case_c": float(c1[-1]),
        "initial_resistance_ohm": float(data["resistance_ohm"][0]),
        "final_resistance_ohm": float(data["resistance_ohm"][-1]),
        "physical_ledger_j": independent_totals,
        "dc_to_bridge_positive_j": total(np.maximum(dc["bridge_j"], 0)),
        "bridge_to_dc_regenerated_j": total(np.maximum(-dc["bridge_j"], 0)),
        "source_blocked_ms": total(dt[dc["source_a"] == 0]) * 1000,
        "winding_to_case_j": total(heat["winding_case_j"]),
        "linear_current_copper_quadrature_j": total(heat["linear_current_copper_j"]),
        "max_cumulative_winding_balance_j": peak(np.cumsum(heat["winding_residual_j"])),
        "max_cumulative_case_balance_j": peak(np.cumsum(heat["case_residual_j"])),
        "max_cumulative_dc_balance_j": peak(np.cumsum(dc["balance_j"])),
        "sampled_fe_flux_error_wb": field_residual,
        "integrated_faraday_max_component_wb": max(peak(induction.real), peak(induction.imag)),
    }
    return data, report


def case_id(row):
    return "/".join(
        (row["case"], row["arm"], row["thermal"], *([row["ablation"]] if row["ablation"] else []))
    )


def read_resolution(directory, field, zero, substeps):
    report = json.loads((directory / "report.json").read_bytes())
    if (
        report["schema"] != "oeal.p9.startup-multiphysics.v1"
        or report["field_table_sha256"] != TABLE_SHA
    ):
        raise ValueError("unexpected multi-physics machine/run")
    for key, expected in {
        "sample_period_s": PERIOD,
        "actuation_delay_ticks": 1,
        "sampled_trip_a": TRIP,
        "pwm_bits": 12,
        "horizon_ms": 30.0,
        "integration_substeps": substeps,
        "load_step_ms": 7.5,
        "ramp_end_ms": 15.0,
        "ambient_c": 25,
    }.items():
        check(key, report[key], expected)
    expected = {(c, a, t, None) for c in CASES for a in ARMS for t in TEMPERATURES}
    extra = {
        ("blind_positive", "alignment_guard", 65, x)
        for x in ("freeze_resistance", "fixed_bus_reading")
    }
    signals, physics = {}, {}
    for entries, keys in ((report["runs"], expected), (report["ablations"], extra)):
        found = {(r["case"], r["arm"], r["initial_c"], r["ablation"]) for r in entries}
        if len(entries) != len(keys) or found != keys:
            raise ValueError("missing or duplicate frozen arm/case/temperature")
        for row in entries:
            if row["thermal"] != ("hot" if row["initial_c"] == 65 else "cold"):
                raise ValueError("inconsistent initial temperature label")
            spec = {
                "source_ohm": SOURCE_R,
                "capacitance_f": CAP,
                "source_v": SOURCE_V,
                "winding_j_per_k": C_W,
                "case_j_per_k": C_CASE,
                "winding_case_k_per_w": R_W_CASE,
                "case_ambient_k_per_w": R_CASE_AIR,
                "phase_resistance_at_25c_ohm": R25,
                "copper_alpha_per_k": ALPHA,
                "ambient_c": AMBIENT,
                "source_receptive": 0,
                "freeze_resistance": int(row["ablation"] == "freeze_resistance"),
                "fixed_bus_reading": int(row["ablation"] == "fixed_bus_reading"),
            }
            for k, v in spec.items():
                check(k, float(row["bridge_config"][k]), v)
            label = case_id(row)
            signals[label], physics[label] = audit_trial(directory, row, zero, field, substeps)
    return signals, physics


def paired(a, b):
    n = min(len(a["tick"]), len(b["tick"]))
    metrics = {}
    for key in (
        "speed_rad_s",
        "iq_a",
        "bus_v",
        "winding_c",
        "case_c",
        "resistance_ohm",
        "copper_j",
        "source_j",
        "bridge_j",
        "cooling_j",
    ):
        delta = b[key][:n] - a[key][:n]
        metrics[key] = {"max_abs": peak(delta), "at_common_end": float(delta[-1])}
    return {"common_end_ms": float(a["t_s"][n - 1] * 1000), "second_minus_first": metrics}


def audit(table, primary, refined):
    zero, field = field_reader(table)
    coarse, first = read_resolution(primary, field, zero, 1)
    fine, second = read_resolution(refined, field, zero, 2)
    qualification = {}
    for label, a in coarse.items():
        b = fine[label]
        n = min(len(a["tick"]), len(b["tick"]))
        maxima = {k: peak(a[k][:n] - b[k][:n]) for k in LIMITS}
        exact_clock = len(a["tick"]) == len(b["tick"])
        tick_delta = abs(len(a["tick"]) - len(b["tick"]))
        same_event = first[label]["status"] == second[label]["status"]
        failed = [k for k in LIMITS if maxima[k] > LIMITS[k]]
        qualification[label] = {
            "matched_control_intervals": n - 1,
            "max_abs_difference": maxima,
            "exceeded_signal_limits": failed,
            "same_terminal_reason": same_event,
            "identical_stop_tick": exact_clock,
            "absolute_stop_tick_difference": tick_delta,
            "within_limits": bool(not failed and tick_delta <= 1 and same_event),
        }
    thermal = {
        f"{c}/{a}": paired(coarse[f"{c}/{a}/cold"], coarse[f"{c}/{a}/hot"])
        for c in CASES
        for a in ARMS
    }
    base = "blind_positive/alignment_guard/hot"
    ablations = {
        mode: paired(coarse[base], coarse[f"{base}/{mode}"])
        for mode in ("freeze_resistance", "fixed_bus_reading")
    }
    return {
        "schema": "oeal.p9.multiphysics-verification.v1",
        "field_table_sha256": TABLE_SHA,
        "limits": LIMITS,
        "max_allowed_stop_tick_difference": 1,
        "refinement": qualification,
        "main_matrix_within_limits": all(
            v["within_limits"] for k, v in qualification.items() if k.count("/") == 2
        ),
        "supplemental_ablations_within_limits": all(
            v["within_limits"] for k, v in qualification.items() if k.count("/") == 3
        ),
        "primary": first,
        "refined": second,
        "paired_hot_minus_cold": thermal,
        "paired_ablation_minus_full": ablations,
        "energy_scope": "Signed DC-source/capacitor/bridge and winding/case/ambient ledgers. "
        "Joule power uses endpoint-square quadrature. The sampled Faraday check "
        "uses all committed substeps of each complete control interval.",
        "voltage_marker": "First logged capacitor endpoint above 16 V; duration sums intervals "
        "whose right endpoint is above the marker. No overvoltage trip is modeled.",
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("table", "primary", "refined", "output"):
        parser.add_argument("--" + key, required=True, type=Path)
    args = parser.parse_args()
    result = audit(args.table, args.primary, args.refined)
    args.output.write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
    if not result["main_matrix_within_limits"]:
        raise SystemExit(
            "Primary 8-pair matrix exceeded refinement thresholds; inspect verification"
        )

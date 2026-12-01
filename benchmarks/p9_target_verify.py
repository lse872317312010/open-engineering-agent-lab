"""Independently audit the signed target speed trials, field interpolation, and timing."""

import argparse
import csv
import hashlib
import json
import math
from pathlib import Path

import numpy as np
from scipy.interpolate import make_interp_spline

TABLE_SHA = "12d7ca8b0b27bba017a6e02e4bb0bad0ffe0c7d48253f1d727b2ba8958af43b6"
PERIOD = 50e-6
HORIZON = 0.030
R = 0.34716
INERTIA = 0.002
DAMPING = 1e-5
BUS = 10.8
TRIP = 0.95
CASES = {
    "nominal": (0.0, 0.042, 2.0),
    "holdout": (2.35, 0.061, 2.0),
    "mirror": (-2.35, -0.061, -2.0),
}
ARMS = ("native_foc", "observer_vhz", "observer_vhz_target_gain")
REFINEMENT = {"speed_rad_s": 0.02, "id_a": 0.01, "iq_a": 0.01, "torque_nm": 0.01}


def reference(case, t):
    return CASES[case][2] * min(max(t / 0.015, 0.0), 1.0)


def speed_metrics(times, actual, case):
    if len(times) != len(actual):
        raise ValueError("unequal speed and clock lengths")
    if not len(times):
        return {"samples": 0, "rmse_rad_s": None, "peak_rad_s": None, "bias_rad_s": None}
    error = np.asarray(actual) - [reference(case, t) for t in times]
    if not np.all(np.isfinite(error)):
        raise ValueError("nonfinite speed score input")
    return {
        "samples": len(times),
        "rmse_rad_s": float(np.sqrt(np.mean(error**2))),
        "peak_rad_s": float(np.max(np.abs(error))),
        "bias_rad_s": float(np.mean(error)),
    }


def stationary(abc):
    a, b, c = np.asarray(abc).T
    return ((2 * a - b - c) + 1j * math.sqrt(3) * (b - c)) / 3


def field_reader(path):
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != TABLE_SHA:
        raise ValueError("unexpected SPMSM_001 field characterization")
    table = json.loads(raw)
    grid = np.empty((91, 3, 3, 4))
    for point in table["points"]:
        d = (-0.6, 0, 0.6).index(point["id_a"])
        q = (-1.5, 0, 1.5).index(point["iq_a"])
        grid[int(point["angle_deg"]), d, q] = point["values"][:4]
    grid[0] = grid[-1] = (grid[0] + grid[-1]) / 2
    spline = make_interp_spline(np.arange(91), grid, k=3, bc_type="periodic")

    def evaluate(theta, id_a, iq_a):
        angles, d, q = map(np.asarray, (theta, id_a, iq_a))
        if np.any(abs(d) > 0.6 + 1e-12) or np.any(abs(q) > 1.5 + 1e-12):
            raise ValueError("accepted state exceeds the calibrated FE current domain")
        samples = spline(np.degrees(angles) % 90)
        di, qi = (d >= 0).astype(int), (q >= 0).astype(int)
        # Tensor-product bilinear current interpolation of a periodic cubic B-spline
        # over mechanical angle. The native solver uses piecewise cubic coefficients.
        xd = np.clip(d / 0.6 + 1 - di, 0, 1)
        xq = np.clip(q / 1.5 + 1 - qi, 0, 1)
        rows = np.arange(len(angles))
        values = np.zeros((len(angles), 4))
        for offset_d, wd in enumerate((1 - xd, xd)):
            for offset_q, wq in enumerate((1 - xq, xq)):
                values += (wd * wq)[:, None] * samples[rows, di + offset_d, qi + offset_q]
        flux_ab = (values[:, 0] + 1j * values[:, 1]) * np.exp(
            1j * (4 * angles + table["electrical_zero_rad"])
        )
        return flux_ab, values[:, 3]

    return table["electrical_zero_rad"], evaluate


def check(name, actual, expected, tol=1e-12):
    if expected is None or actual is None:
        if actual is not expected:
            raise ValueError(f"{name} missing on only one side")
        return 0.0
    err = np.asarray(actual) - np.asarray(expected)
    peak = float(np.max(np.abs(err))) if err.size else 0.0
    if not math.isfinite(peak) or peak > tol:
        raise ValueError(f"{name} discrepancy {peak:g} exceeds {tol:g}")
    return peak


def control_record(path, controller):
    with path.open() as f:
        rows = list(csv.DictReader(f, delimiter="\t"))
    if not rows:
        raise ValueError(f"empty trace {path.name}")
    names = (
        "tick t_s speed_ref_rad_s speed_rad_s theta_rad id_a iq_a torque_nm load_nm "
        "flux_alpha_wb flux_beta_wb v_alpha_v v_beta_v flux_residual_wb speed_residual_rad_s"
    ).split()
    for phase in "abc":
        names.extend([f"i_{phase}_a", f"applied_duty_{phase}", f"requested_duty_{phase}"])
    values = {name: np.array([float(r[name]) for r in rows]) for name in names}
    diagnostic = (
        ["iq_reference_a"]
        if controller == "native_foc"
        else ["observer_u_alpha_v", "observer_u_beta_v", "theta_s_elec_rad", "psi_ref_wb"]
    )
    for name in diagnostic:
        values[name] = np.array([float(row[name]) for row in rows[1:]])
    if not all(np.isfinite(v).all() for v in values.values()):
        raise ValueError("nonfinite trace")
    return values


def verify_trace(case, arm, data, rec, zero, field, coarse):
    t = data["t_s"]
    n = len(t) - 1
    expected_ticks = np.arange(n + 1)
    check("tick", data["tick"], expected_ticks, 0.0)
    check("clock", t, expected_ticks * PERIOD)
    check("speed reference", data["speed_ref_rad_s"], [reference(case, x) for x in t])
    check("signed step load", data["load_nm"], np.where(expected_ticks > 150, CASES[case][1], 0))
    current = np.column_stack([data[f"i_{p}_a"] for p in "abc"])
    requested = np.column_stack([data[f"requested_duty_{p}"] for p in "abc"])
    applied = np.column_stack([data[f"applied_duty_{p}"] for p in "abc"])
    if not np.all((requested >= 0) & (requested <= 1)):
        raise ValueError("requested duty outside linear [0,1] bridge port")
    check("initial neutral command", requested[0], 0.5)
    check("initial neutral bridge", applied[0], 0.5)
    check("physical actuation delay", applied[1:], requested[:-1])
    u_applied = stationary(BUS * applied)
    check("average bridge voltage", data["v_alpha_v"] + 1j * data["v_beta_v"], u_applied)
    if arm != "native_foc":
        u_observer = data["observer_u_alpha_v"] + 1j * data["observer_u_beta_v"]
        check("observer realized voltage", u_observer, (u_applied[1:] + u_applied[:-1]) / 2)
        if n:
            check("fixed initial observer angle", data["theta_s_elec_rad"][0], 0.0)
            check("target flux reference", data["psi_ref_wb"], 0.06548)
    elif np.any(np.abs(data["iq_reference_a"]) > 0.88 + 1e-12):
        raise ValueError("encoder controller current reference exceeds limit")
    w, theta = data["speed_rad_s"], data["theta_rad"]
    check("initial angle", theta[0], math.radians(CASES[case][0]))
    check("initial speed", w[0], 0)
    check("initial current", current[0], 0)
    check("three-wire current", current.sum(axis=1), 0)
    i_ab = stationary(current)
    dq = i_ab * np.exp(-1j * (4 * theta + zero))
    frame_peak = check("dq frame", data["id_a"] + 1j * data["iq_a"], dq)
    psi, torque = field(theta, dq.real, dq.imag)
    psi_peak = check("independent FE flux", data["flux_alpha_wb"] + 1j * data["flux_beta_wb"], psi)
    torque_peak = check("independent FE torque", data["torque_nm"], torque)
    if np.any(data["flux_residual_wb"] < 0) or np.any(data["speed_residual_rad_s"] < 0):
        raise ValueError("invalid negative reported absolute residual")
    check("reported substep flux convergence", data["flux_residual_wb"], 0, 2e-10)
    check("reported substep speed convergence", data["speed_residual_rad_s"], 0, 3e-7)
    balance = None
    if coarse:
        # All retained full 50-µs steps in the frozen cases use the prescribed trapezoid.
        flux = np.diff(psi) - PERIOD * (u_applied[1:] - R * (i_ab[:-1] + i_ab[1:]) / 2)
        momentum = np.diff(w) - PERIOD / INERTIA * (
            (torque[:-1] + torque[1:]) / 2 - data["load_nm"][1:] - DAMPING * (w[:-1] + w[1:]) / 2
        )
        balance = {
            "stationary_flux_component_peak_wb": check(
                "Faraday balance", np.r_[flux.real, flux.imag], 0, 2e-10
            ),
            "momentum_peak_rad_s": check("shaft balance", momentum, 0, 3e-7),
            "angle_peak_rad": check(
                "rotor integration", np.diff(theta), PERIOD * (w[:-1] + w[1:]) / 2
            ),
        }
    current_peak = np.max(abs(current), axis=1)
    trips = np.flatnonzero(current_peak >= TRIP)
    if rec["completed_steps"] != n or n > round(HORIZON / PERIOD):
        raise ValueError("invalid endpoint count")
    check("terminal timestamp", rec["stop_ms"], t[-1] * 1000)
    if rec["status"] == "sampled_overcurrent":
        if trips.tolist() != [n]:
            raise ValueError("trip does not match first sampled threshold crossing")
        check("trip threshold", rec["event"]["threshold_a"], TRIP)
        check("trip current", rec["event"]["phase_current_abc_a"], current[n])
        check("trip time", rec["event"]["detected_ms"], t[-1] * 1000)
    elif rec["status"] == "completed":
        if trips.size or n != round(HORIZON / PERIOD) or rec["event"] is not None:
            raise ValueError("completion disagrees with protection or horizon")
    elif rec["status"] == "field_domain_stop":
        event = rec["event"]
        if (
            trips.size
            or event["command_tick"] != n
            or event["trial_type"] != "nonlinear_solver_trial"
            or abs(event["last_id_a"]) > 0.6 + 1e-12
            or abs(event["last_iq_a"]) > 1.5 + 1e-12
            or not (
                t[-1] * 1000 - 1e-10
                <= event["last_in_domain_ms"]
                < event["attempted_ms"]
                <= (t[-1] + PERIOD) * 1000 + 1e-10
            )
            or not (
                abs(event["trial_id_a"]) > 0.6 + 1e-12 or abs(event["trial_iq_a"]) > 1.5 + 1e-12
            )
        ):
            raise ValueError("invalid current-domain stop")
    else:
        raise ValueError("unknown terminal status")
    full_score = speed_metrics(t[1:], w[1:], case)
    check("reported RMSE", rec["metrics"]["speed_rmse_rad_s"], full_score["rmse_rad_s"])
    check(
        "reported phase peak",
        rec["metrics"]["peak_phase_a"],
        np.max(current_peak[1:]) if n else None,
    )
    check(
        "reported torque peak",
        rec["metrics"]["peak_torque_nm"],
        np.max(abs(torque[1:])) if n else None,
    )
    check("reported terminal speed", rec["metrics"]["end_speed_rad_s"], w[-1])
    return {
        "status": rec["status"],
        "stop_ms": rec["stop_ms"],
        "phase_peak_a": float(np.max(current_peak)),
        "id_peak_a": float(np.max(abs(dq.real))),
        "iq_peak_a": float(np.max(abs(dq.imag))),
        "experienced_load_step": bool(np.any(data["load_nm"])),
        "speed_score": full_score,
        "start_field_torque_nm": float(torque[0]),
        "frame_peak_a": frame_peak,
        "independent_field_peak_wb": psi_peak,
        "independent_field_peak_nm": torque_peak,
        "coarse_trapezoid_balance": balance,
    }


def read_run(path, zero, field, substeps):
    info = json.loads((path / "report.json").read_bytes())
    if (
        info["schema"] != "oeal.p9.target-loop.v1"
        or info["cycle_table_sha256"] != TABLE_SHA
        or info["integration_substeps"] != substeps
        or info["pole_pairs"] != 4
        or info["actuation_delay_ticks"] != 1
        or [c["key"] for c in info["cases"]] != list(CASES)
    ):
        raise ValueError("unexpected model, timing or case set")
    constants = {
        "phase_trip_a": TRIP,
        "current_reference_limit_a": 0.88,
        "stiff_dc_bus_v": BUS,
        "mechanical_inertia_kg_m2": INERTIA,
        "viscous_nm_s_rad": DAMPING,
        "fixed_resistance_ohm": R,
        "sample_s": PERIOD,
        "horizon_ms": HORIZON * 1000,
        "load_step_ms": 7.5,
        "ramp_end_ms": 15,
        "speed_target_rad_s": 2,
    }
    for name, expected in constants.items():
        check(name, info[name], expected)
    all_data, audited = {}, {}
    for case in info["cases"]:
        name = case["key"]
        angle, load, speed = CASES[name]
        check(
            "operating point",
            (case["angle_deg"], case["load_nm"], case["direction"]),
            (angle, load, math.copysign(1, speed)),
        )
        if set(case["controllers"]) != set(ARMS):
            raise ValueError("incomplete trial arms")
        rows, grading = {}, {}
        for arm, rec in case["controllers"].items():
            trace = path / name / (arm + ".tsv")
            if (
                hashlib.sha256(trace.read_bytes()).hexdigest() != rec["trace_sha256"]
                or trace.relative_to(path).as_posix() != rec["trace_path"]
            ):
                raise ValueError("trace fingerprint or identity mismatch")
            rows[arm] = control_record(trace, arm)
            grading[arm] = verify_trace(name, arm, rows[arm], rec, zero, field, substeps == 1)
        common = min(len(r["t_s"]) - 1 for r in rows.values())
        check("common clock", case["common_ms"], common * PERIOD * 1000)
        if case["common_steps"] != common:
            raise ValueError("common prefix must use the shortest accepted trial")
        end = slice(1, common + 1)
        for arm, r in rows.items():
            grade = speed_metrics(r["t_s"][end], r["speed_rad_s"][end], name)
            m = case["controllers"][arm]["common_metrics"]
            check("common prefix RMSE", m["speed_rmse_rad_s"], grade["rmse_rad_s"])
            check("common terminal speed", m["end_speed_rad_s"], r["speed_rad_s"][common])
            check(
                "common peak torque",
                m["peak_torque_nm"],
                np.max(abs(r["torque_nm"][end])) if common else None,
            )
            check(
                "common peak phase current",
                m["peak_phase_a"],
                max(np.max(abs(r[f"i_{p}_a"][end])) for p in "abc") if common else None,
            )
            grading[arm]["common_speed_score"] = grade
        all_data[name], audited[name] = rows, grading
    return all_data, audited


def audit(table, results, refined):
    zero, field = field_reader(table)
    coarse, full = read_run(results, zero, field, 1)
    fine, half = read_run(refined, zero, field, 2)
    convergence = {}
    for case in CASES:
        convergence[case] = {}
        for arm in ARMS:
            a, b = coarse[case][arm], fine[case][arm]
            n = min(len(a["t_s"]), len(b["t_s"]))
            delta = {key: float(np.max(abs(a[key][:n] - b[key][:n]))) for key in REFINEMENT}
            same_event = full[case][arm]["status"] == half[case][arm]["status"]
            same_tick = len(a["t_s"]) == len(b["t_s"])
            convergence[case][arm] = {
                "matched_intervals": n - 1,
                "max_abs_difference": delta,
                "same_terminal_status": same_event,
                "same_terminal_tick": same_tick,
                "within_predeclared_limits": bool(
                    all(delta[k] <= v for k, v in REFINEMENT.items()) and same_event and same_tick
                ),
            }
    return {
        "schema": "oeal.p9.target-loop-verification.v1",
        "field_table_sha256": TABLE_SHA,
        "signed_error": "actual minus signed mechanical speed reference at each 50 us endpoint",
        "refinement_limits": REFINEMENT,
        "coarse": full,
        "refined": half,
        "refinement_comparisons": convergence,
        "all_refinements_within_limits": all(
            a["within_predeclared_limits"] for c in convergence.values() for a in c.values()
        ),
    }


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    for option in ("table", "results", "refined", "output"):
        cli.add_argument("--" + option, required=True, type=Path)
    args = cli.parse_args()
    result = audit(args.table, args.results, args.refined)
    args.output.write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
    if not result["all_refinements_within_limits"]:
        raise SystemExit(
            "Refinement thresholds or event-clock agreement failed; see verification output"
        )

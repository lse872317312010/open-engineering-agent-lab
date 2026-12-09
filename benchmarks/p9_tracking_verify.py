"""Audit v55 field-based admission, sensor ports and complete switched tracking trials."""

import argparse
import csv
import hashlib
import json
import math
from pathlib import Path

import numpy as np
from p9_target_verify import (
    DAMPING,
    INERTIA,
    PERIOD,
    REFINEMENT,
    TABLE_SHA,
    field_reader,
    stationary,
)
from scipy.interpolate import PPoly, make_interp_spline

CASES = {
    "train_positive": (7.34, 1, 0.015),
    "train_negative": (7.66, -1, 0.015),
    "holdout_a_positive": (22.33, 1, 0.018),
    "holdout_a_negative": (22.67, -1, 0.018),
    "holdout_b_positive": (52.30, 1, 0.020),
    "holdout_b_negative": (52.70, -1, 0.020),
    "prior_nominal": (0.0, 1, 0.042),
    "prior_blind_positive": (4.65, 1, 0.053),
}
ARMS = ("sensorless_guard", "encoder_pi", "encoder_map")
LIMITS = {**REFINEMENT, "bus_v": 0.005, "winding_c": 0.002}


def reference_motion(case, t):
    theta0, direction, load_size = CASES[case]
    t = np.asarray(t, dtype=float)
    if case.startswith("prior_"):
        u = np.minimum(t / 0.015, 1)
        speed = 2 * u
        accel = np.where(t < 0.015, 2 / 0.015, 0.0)
        travel = 0.015 * u**2 + 2 * np.maximum(t - 0.015, 0)
        load = np.where(t >= 0.0075, load_size, 0.0)
    else:
        u = np.clip(t / 0.024, 0, 1)
        speed = 0.2 * (1 - np.cos(np.pi * u))
        accel = np.where(t < 0.024, 0.2 * np.pi / 0.024 * np.sin(np.pi * u), 0.0)
        travel = 0.2 * 0.024 * (u - np.sin(np.pi * u) / np.pi) + 0.4 * np.maximum(t - 0.024, 0)
        z = np.clip((t - 0.0075) / 0.0025, 0, 1)
        load = 0.5 * load_size * (1 - np.cos(np.pi * z))
    speed, accel, load = direction * speed, direction * accel, direction * load
    return (
        theta0 + np.rad2deg(direction * travel),
        speed,
        accel,
        load,
        INERTIA * accel + DAMPING * speed + load,
    )


def verdict(omega, ref, phase_sample_peak_a, phase_edge_peak_a, bus_edge_peak_v, completed, band):
    if len(omega) != len(ref) or completed and len(omega) != 601:
        raise ValueError("full run requires 601 physical-clock records including initialization")
    tail = float(max(abs(np.asarray(omega)[-100:] - np.asarray(ref)[-100:]))) if completed else None
    tracking = bool(completed and tail <= band)
    sample_ok, dwell_ok, bus_ok = (
        bool(phase_sample_peak_a < 0.95),
        bool(phase_edge_peak_a < 0.95),
        bool(bus_edge_peak_v <= 16),
    )
    electrical = bool(completed and sample_ok and dwell_ok and bus_ok)
    return {
        "tracking": tracking,
        "electrical": electrical,
        "joint": tracking and electrical,
        "tail_peak_rad_s": tail,
        "sample_current_ok": sample_ok,
        "dwell_current_ok": dwell_ok,
        "bus_ok": bus_ok,
    }


def checked(label, actual, expected, tolerance=1e-11):
    delta = np.asarray(actual) - np.asarray(expected)
    err = float(max(abs(delta.ravel()), default=0))
    if not np.isfinite(delta).all() or err > tolerance:
        raise ValueError(f"{label} mismatch {err:.5g} > {tolerance:g}")
    return err


def periodic_range(curve, stationary_deg, left_deg, right_deg):
    """Exact polynomial-extremum values on each interval for a 90°-periodic curve."""
    left, right = np.broadcast_arrays(left_deg, right_deg)
    if np.any(right < left):
        raise ValueError("backward angular range")
    start, end = curve(left % 90), curve(right % 90)
    low, high = np.minimum(start, end), np.maximum(start, end)
    for x in stationary_deg:
        n = np.ceil((left - x) / 90)
        covered = x + 90 * n <= right
        y = curve(x)
        low = np.where(covered, np.minimum(low, y), low)
        high = np.where(covered, np.maximum(high, y), high)
    return low, high


def curves_from_table(path):
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != TABLE_SHA:
        raise ValueError("unknown FE grid version")
    points = json.loads(raw)["points"]
    knots = np.arange(91)
    node = np.zeros((3, 91))
    for p in points:
        if p["id_a"] == 0:
            node[int(p["iq_a"] / 1.5) + 1, int(p["angle_deg"])] = p["values"][3]
    node[:, 0] = node[:, -1] = (node[:, 0] + node[:, -1]) / 2

    def interpolate(y):
        # The native field uses a power-basis cubic on each degree. Build instead from
        # a periodic B-spline, then find derivative zeros on the entire mechanical cycle.
        curve = make_interp_spline(knots, y, k=3, bc_type="periodic")
        roots = PPoly.from_spline(curve).derivative().roots(extrapolate=False)
        return curve, roots[(roots >= 0) & (roots < 90)]

    minimum_slope = []
    for diff in np.diff(node, axis=0):
        curve, roots = interpolate(diff / 1.5)
        slope, _ = periodic_range(curve, roots, np.array([0.0]), np.array([90.0]))
        minimum_slope.append(float(slope[0]))
    if min(minimum_slope) <= 0:
        raise ValueError("q-current monotonicity fails at some mechanical angle")
    values = [(2 * node[1] + node[0]) / 3, node[1], (2 * node[1] + node[2]) / 3]
    return [interpolate(v) for v in values], min(minimum_slope)


def load_tsv(path):
    with path.open() as f:
        return list(csv.DictReader(f, delimiter="\t"))


def series(rows, key):
    a = np.asarray([float(x[key]) for x in rows])
    if not np.isfinite(a).all():
        raise ValueError(f"nonfinite {key}")
    return a


def audit_plan(table, plan_dir, field, zero, curves):
    planned = json.loads((plan_dir / "plan.json").read_bytes())
    if (
        planned["schema"] != "oeal.p9.tracking-plan.v1"
        or planned["field_table_sha256"] != TABLE_SHA
        or planned["closed_loop_data_used"]
    ):
        raise ValueError("expected frozen pre-run FE planning evidence")
    records = {r["key"]: r for r in planned["cases"]}
    if len(planned["cases"]) != 8 or set(records) != set(CASES):
        raise ValueError("missing planned operating point")
    results = {}
    for case in CASES:
        record = records[case]
        file = plan_dir / (case + ".tsv")
        if record["trace_sha256"] != digest(file):
            raise ValueError("plan trace hash mismatch")
        rows = load_tsv(file)
        if len(rows) != 601:
            raise ValueError("required 601 feasibility clocks")
        k = np.arange(601)
        t = k * PERIOD
        theta, w, acc, load, required = reference_motion(case, t)
        for col, expected in (
            ("tick", k),
            ("t_s", t),
            ("theta_ref_rad", np.deg2rad(theta)),
            ("speed_ref_rad_s", w),
            ("accel_ref_rad_s2", acc),
            ("load_nm", load),
            ("required_nm", required),
        ):
            checked(col, series(rows, col), expected)
        lower, middle, upper = [sp(theta % 90) for sp, _ in curves]
        _, critical_lower = periodic_range(*curves[0], theta - 0.025, theta + 0.025)
        critical_upper, _ = periodic_range(*curves[2], theta - 0.025, theta + 0.025)
        static_margin = np.minimum(required - lower, upper - required)
        robust = np.minimum(required - critical_lower, critical_upper - required)
        for col, val in (
            ("torque_low_nm", lower),
            ("cogging_nm", middle),
            ("torque_high_nm", upper),
            ("margin_nm", static_margin),
            ("corridor_low_nm", critical_lower),
            ("corridor_high_nm", critical_upper),
            ("corridor_margin_nm", robust),
        ):
            checked(col, series(rows, col), val, 1e-9)
        iq = np.where(
            required < middle,
            0.5 * (required - middle) / (middle - lower),
            0.5 * (required - middle) / (upper - middle),
        )
        within = static_margin >= -1e-12
        direct_error = None
        voltage_error = None
        max_voltage = None
        acquisition_v = None
        if within.any():
            phi = np.deg2rad(theta[within])
            good_iq = iq[within]
            flux, torque = field(phi, np.zeros(len(phi)), good_iq)
            direct_error = checked(
                "inverse iq ref vs independent FE torque", torque, required[within]
            )
            checked(
                "inverse reference",
                np.array(
                    [float(row["iq_ref_a"]) for row, ok in zip(rows, within, strict=True) if ok]
                ),
                good_iq,
                1e-9,
            )
            all_flux = np.full(len(t), np.nan + 1j * np.nan)
            all_current = all_flux.copy()
            all_flux[within] = flux
            all_current[within] = 1j * good_iq * np.exp(1j * (zero + 4 * phi))
            if within[1]:
                initial_flux = field(np.deg2rad(theta[:1]), np.zeros(1), np.zeros(1))[0][0]
                acquisition_v = float(abs((all_flux[1] - initial_flux) / PERIOD
                                          + .34716 * all_current[1] / 2))
                checked("startup voltage from actual zero state",
                        record["first_interval_v_if_acquired_from_zero"], acquisition_v, 2e-9)
            voltage = np.abs(
                np.diff(all_flux) / PERIOD + 0.34716 * (all_current[1:] + all_current[:-1]) / 2
            )
            valid = within[:-1] & within[1:]
            stored = [x["voltage_to_next_v"] for x in rows[:-1]]
            if [bool(v) for v in stored] != list(valid) or rows[-1]["voltage_to_next_v"]:
                raise ValueError("unavailable reference voltage must be omitted")
            if valid.any():
                voltage_error = checked(
                    "interval mean Faraday voltage",
                    [float(v) for v in stored if v],
                    voltage[valid],
                    2e-9,
                )
                max_voltage = float(max(voltage[valid]))
        checked("summary margin", record["corridor_min_margin_nm"], min(robust))
        checked("summary feasibility", record["corridor_feasible_clocks"], sum(robust >= 0), 0)
        results[case] = {
            "center_minimum_margin_nm": float(min(static_margin)),
            "corridor_minimum_margin_nm": float(min(robust)),
            "minimum_margin_time_ms": float(t[np.argmin(robust)] * 1000),
            "corridor_samples_inside": int(np.sum(robust >= -1e-12)),
            "clocks": 601,
            "zero_current_initial_torque_nm": float(middle[0]),
            "initial_required_nm": float(required[0]),
            "initial_inverse_iq_a": float(iq[0]) if within[0] else None,
            "voltage_peak_v": max_voltage,
            "acquire_ideal_current_in_first_interval_v": acquisition_v,
            "assumed_planning_voltage_v": 10/math.sqrt(3),
            "voltage_numeric_reconstruction_error_v": voltage_error,
            "direct_field_torque_reconstruction_error_nm": direct_error,
        }
    scan = load_tsv(plan_dir / "angle_scan.tsv")
    if len(scan) != 1800 or digest(plan_dir / "angle_scan.tsv") != planned["angle_scan"]["sha256"]:
        raise ValueError("wrong full-period angle scan")
    count = []
    for index, key in enumerate(("train_positive", "train_negative")):
        subset = scan[index * 900 : (index + 1) * 900]
        base = np.arange(900) / 10
        deg, _, _, _, req = reference_motion(key, t)
        angles = (base[:, None] + deg[None, :] - CASES[key][0]) % 90
        margin = np.minimum(req - curves[0][0](angles), curves[2][0](angles) - req).min(axis=1)
        checked("scan direction", series(subset, "direction"), CASES[key][1], 0)
        checked("scan start", series(subset, "initial_deg"), base)
        checked("full-period origin margin", series(subset, "center_min_margin_nm"), margin, 1e-9)
        checked(
            "full-period origin feasibility",
            series(subset, "center_feasible"),
            (margin >= 0).astype(int),
            0,
        )
        count.append(int(np.count_nonzero(margin >= 0)))
    results["full_period_scan"] = {
        "initial_angles_per_direction": 900,
        "angle_step_deg": 0.1,
        "admitted_positive": count[0],
        "admitted_negative": count[1],
    }
    return results


def check_sensor_ports(
    arm, rows, measured_i, bus, theta, omega, ref, zero, curves, core, upstream, cfg
):
    issued = np.column_stack([series(rows[1:], "requested_duty_" + p) for p in "abc"])
    if arm == "sensorless_guard":
        from p9_target_startup import build

        vhz = build("alignment_guard", upstream)
        repeat = [
            vhz.step(i_abc_a=tuple(i), dc_bus_v=v, speed_ref_rad_s=w)
            for i, v, w in zip(measured_i, bus, ref, strict=True)
        ]
        return checked(
            "sensorless replay using only phase currents, measured bus and command",
            issued,
            repeat,
            1e-9,
        )
    e = ref - omega
    accel = np.diff(np.r_[0.0, ref]) / PERIOD
    ff = INERTIA * accel + DAMPING * ref
    shaft = theta + 0.0
    frame = zero + 4 * shaft
    dq = stationary(measured_i) * np.exp(-1j * frame)

    def observed(key):
        return series(rows[1:], key)

    for key, x in (
        ("encoder_angle_rad", theta),
        ("encoder_speed_rad_s", omega),
        ("reference_accel_rad_s2", accel),
        ("encoder_id_meas_a", dq.real),
        ("encoder_iq_meas_a", dq.imag),
        ("torque_ff_nm", ff),
        ("speed_error_rad_s", e),
    ):
        checked(key, observed(key), x, 1e-9)
    map_arm = arm == "encoder_map"
    if (
        bool(cfg["torque_map"]) != map_arm
        or cfg["load_port"]
        or cfg["torque_map_static_rows"] != (273 if map_arm else 0)
    ):
        raise ValueError("incorrect encoder/torque-map input boundary")
    if map_arm:
        low, middle, high = [s(np.rad2deg(theta) % 90) for s, _ in curves]
    else:
        z = np.zeros_like(theta)
        low, middle, high = z - 0.19644, z, z + 0.19644
    integral = observed("speed_integrator_nm")
    previous = np.r_[0.0, integral[:-1]]
    delta = PERIOD * 125 * e
    request = ff + e + previous + delta
    clipped = np.clip(request, low, high)
    should_integrate = (
        (request == clipped) | ((request > high) & (delta < 0)) | ((request < low) & (delta > 0))
    )
    iq = 0.5 * (clipped - middle) / np.where(clipped >= middle, high - middle, middle - low)
    for key, x in (
        ("min_available_torque_nm", low),
        ("max_available_torque_nm", high),
        ("commissioned_zero_torque_nm", middle),
        ("torque_request_nm", request),
        ("iq_reference_a", iq),
        ("speed_integrator_nm", previous + np.where(should_integrate, delta, 0)),
    ):
        checked(key, observed(key), x, 1e-9)
    checked("actuator current cap", np.maximum(0, abs(iq) - 0.5), 0)
    # Reuse just the compiled C inner PI. The outer loop and torque map have been
    # reconstructed above from the permitted sensors, without reading true torque.
    v_dq = []
    state = [0.0, 0.0]
    for i, w, dc, iq_command in zip(dq, omega, bus, iq, strict=True):
        params = [
            cfg["current_kp_d_v_per_a"],
            4500 * 0.34716,
            cfg["current_kp_q_v_per_a"],
            4500 * 0.34716,
            dc / math.sqrt(3),
            0.5,
            4500.0,
        ]
        inputs = [
            0,
            iq_command,
            i.real,
            i.imag,
            PERIOD,
            -4 * w * 0.00135 * i.imag,
            4 * w * (0.06548 + 0.00135 * i.real),
        ]
        status, out = core.step(params, state, inputs)
        if status:
            raise ValueError("independent matched C inner PI failed")
        state = out[-2:]
        v_dq.append(complex(out[0], out[1]))
    v_dq = np.asarray(v_dq)
    checked(
        "inner dq voltage", v_dq, observed("vd_command_v") + 1j * observed("vq_command_v"), 2e-6
    )
    u = v_dq * np.exp(1j * frame)
    u = u / np.maximum(1.0, abs(u) * math.sqrt(3) / bus)
    phases = (u[:, None] * np.exp(-2j * math.pi * np.arange(3) / 3)).real
    compare = 0.5 + (phases - (phases.max(axis=1) + phases.min(axis=1))[:, None] / 2) / bus[:, None]
    return checked("encoder duty replay", compare, issued, 5e-7)


def digest(file):
    return hashlib.sha256(file.read_bytes()).hexdigest()


def load_trial(root, rec, substeps, field, zero, curves, core, upstream):
    case, arm = rec["case"], rec["arm"]
    trace = root / case / (arm + ".tsv")
    edgepath = root / case / (arm + "-edges.npz")
    if digest(trace) != rec["trace_sha256"] or digest(edgepath) != rec["edges_sha256"]:
        raise ValueError("invalid trial provenance")
    if (
        rec["trace_path"] != trace.relative_to(root).as_posix()
        or rec["edges_path"] != edgepath.relative_to(root).as_posix()
    ):
        raise ValueError("wrong arm/file identity")
    rows = load_tsv(trace)
    data = {
        k: series(rows, k)
        for k in (
            "tick",
            "t_s",
            "theta_rad",
            "speed_rad_s",
            "speed_ref_rad_s",
            "id_a",
            "iq_a",
            "torque_nm",
            "bus_v",
            "winding_c",
            "flux_alpha_wb",
            "flux_beta_wb",
        )
    }
    t = data["t_s"]
    n = len(t) - 1
    checked("ticks", data["tick"], np.arange(n + 1), 0)
    checked("clock", t, np.arange(n + 1) * PERIOD)
    theo, w, acc, load, required = reference_motion(case, t)
    for key, x in (
        ("speed_ref_rad_s", w),
        ("analytic_ref_accel_rad_s2", acc),
        ("ideal_mechanical_angle_rad", np.deg2rad(theo)),
        ("ideal_required_torque_nm", required),
        ("load_nm", np.r_[0.0, load[:-1]]),
    ):
        checked(key, series(rows, key), x, 1e-10)
    checked("initial mechanical angle", data["theta_rad"][0], np.deg2rad(CASES[case][0]))
    checked("initial speed", data["speed_rad_s"][0], 0)
    checked("cold winding", data["winding_c"][0], 25)
    checked("sampled bus", series(rows, "controller_bus_v"), np.r_[10.8, data["bus_v"][:-1]])
    with np.load(edgepath, allow_pickle=False) as f:
        edge = dict(f)
    k0, k1 = edge["start_s"], edge["end_s"]
    dt = k1 - k0
    kt = edge["tick"]
    gates = (edge["gate_bits"][:, None] & [4, 2, 1]) > 0
    if np.any(dt <= 0) or kt[0] != 0 or np.any((np.diff(kt) < 0) | (np.diff(kt) > 1)):
        raise ValueError("broken switch time or gate group")
    checked("switch interval continuity", k0, np.r_[0.0, k1[:-1]])
    if substeps == 2:
        if not np.array_equal(gates[::2], gates[1::2]):
            raise ValueError("not half-dwell refinement")
        checked("two equal full-gate subdivisions", dt[::2], dt[1::2])
    starts = np.r_[0, np.flatnonzero(np.diff(kt)) + 1]
    if len(starts) != n and not (rec["status"] == "field_domain_stop" and len(starts) == n + 1):
        raise ValueError("unexplained partial or missing control interval")
    ends = np.r_[starts[1:] - 1, len(kt) - 1][:n]
    checked("PWM sample times", k0[starts], np.arange(len(starts)) * PERIOD)
    checked("complete tick endpoints", k1[ends], t[1:])

    def sums(x):
        return np.add.reduceat(x, starts, axis=0)[:n]

    i1 = np.column_stack([edge["i" + p + "_a"] for p in "abc"])
    i0 = np.vstack([np.zeros(3), i1[:-1]])
    phases = np.column_stack([series(rows, "i_" + p + "_a") for p in "abc"])
    checked("current measurements", phases, np.vstack([np.zeros(3), i1[ends]]))
    checked("three-wire field", i1.sum(axis=1), 0)
    applied = np.column_stack([series(rows, "applied_duty_" + p) for p in "abc"])
    req = np.column_stack([series(rows, "requested_duty_" + p) for p in "abc"])
    checked("starting neutral bridge", applied[0], 0.5)
    checked("one-sample pipeline", applied[1:], req[:-1])
    checked(
        "quantized real-duty integral",
        sums(dt[:, None] * gates) / PERIOD,
        np.rint(4096 * applied[1:]) / 4096,
        2e-11,
    )
    vm = edge["bus_mid_v"]
    ve = edge["bus_v"]
    vs = np.r_[10.8, ve[:-1]]
    checked("bus midpoint", vm, (ve + vs) / 2, 5e-10)
    u = stationary(gates * vm[:, None])
    bridge_a = (gates * (i1 + i0) / 2).sum(axis=1)
    source_a = np.maximum(0, 10.8 - vm)
    sink = np.maximum(0, (vm - 12) / 2)
    checked("source current", source_a, edge["source_a"])
    checked("bridge current", bridge_a, edge["bridge_a"])
    checked("receptive sink", sink, edge["sink_a"])
    checked("capacitor charge", 80e-6 * (ve - vs), dt * (source_a - sink - bridge_a), 3e-14)
    checked("bus sample", data["bus_v"], np.r_[10.8, ve[ends]])
    dq = stationary(phases) * np.exp(-1j * (zero + 4 * data["theta_rad"]))
    checked("rotor dq", dq, data["id_a"] + 1j * data["iq_a"])
    flux, torque = field(data["theta_rad"], dq.real, dq.imag)
    checked("FE torque", torque, data["torque_nm"])
    checked("FE flux", flux, data["flux_alpha_wb"] + 1j * data["flux_beta_wb"])
    tw = edge["winding_c"]
    r = 0.3 * (1 + 0.00393 * ((tw + np.r_[25.0, tw[:-1]]) / 2 - 25))
    faraday = np.diff(flux) - sums(dt * (u - r * stationary((i0 + i1) / 2)))
    if np.any(abs(faraday) > 3e-10 * sums(np.ones(len(kt)))):
        raise ValueError("field integration mismatch")
    peak_edge = float(np.max(abs(i1)))
    peak_sample = float(np.max(abs(phases)))
    phase_peaks = np.max(abs(phases), axis=1)
    crossed = np.flatnonzero(phase_peaks >= 0.95)
    if rec["status"] == "sampled_overcurrent":
        if crossed.tolist() != [n]:
            raise ValueError("not the first measured overcurrent")
    elif rec["status"] == "completed":
        if n != 600 or crossed.size:
            raise ValueError("incorrect completion")
    elif rec["status"] != "field_domain_stop" or crossed.size:
        raise ValueError("incorrect stop reason")
    band = 0.2 if case.startswith("prior_") else 0.04
    grade = verdict(
        data["speed_rad_s"],
        w,
        peak_sample,
        peak_edge,
        max(10.8, float(max(ve))),
        rec["status"] == "completed",
        band,
    )
    chk = rec["tracking"]
    if grade["joint"] != chk["passed"] or grade["electrical"] != (
        chk["completed"] and chk["bus_pass"] and chk["edge_current_pass"]
    ):
        raise ValueError("reported physical grade differs")
    if grade["tracking"] != chk["speed_pass"] or chk["tail_samples"] != (100 if n == 600 else 0):
        raise ValueError("tail grade differs")
    checked("tail band", chk["tail_band_rad_s"], band)
    if grade["tail_peak_rad_s"] is not None:
        checked("tail peak", chk["tail_peak_error_rad_s"], grade["tail_peak_rad_s"])
    error = check_sensor_ports(
        arm,
        rows,
        phases[:-1],
        data["bus_v"][:-1],
        data["theta_rad"][:-1],
        data["speed_rad_s"][:-1],
        w[:-1],
        zero,
        curves,
        core,
        upstream,
        rec["controller_config"],
    )
    grade.update(
        {
            "status": rec["status"],
            "stop_ms": float(t[-1] * 1000),
            "tail_band_rad_s": band,
            "peak_sample_a": peak_sample,
            "peak_switch_endpoint_a": peak_edge,
            "peak_bus_v": max(10.8, float(max(ve))),
            "minimum_bus_v": min(10.8, float(min(ve))),
            "final_speed_rad_s": float(data["speed_rad_s"][-1]),
            "intervals": len(dt),
            "duty_replay_peak_abs": error,
            "faraday_peak_wb": float(max(abs(faraday), default=0)),
            "actual_max_departure_from_planned_angle_deg": float(
                max(abs(np.rad2deg(data["theta_rad"]) - theo))
            ),
            "samples_outside_planned_angle_corridor": int(
                np.sum(abs(np.rad2deg(data["theta_rad"]) - theo) > 0.025)
            ),
            "rmse_on_retained_clock_rad_s": float(
                np.sqrt(np.mean((data["speed_rad_s"][1:] - w[1:]) ** 2))
            )
            if n
            else None,
        }
    )
    return data, grade


def audit(table, plan_dir, primary, refined, upstream):
    from tempfile import TemporaryDirectory

    from p4_native_pi import NativePI32

    field_zero, field = field_reader(table)
    curves, slope = curves_from_table(table)
    plan = audit_plan(table, plan_dir, field, field_zero, curves)
    campaigns = {}
    waveforms = {}
    with TemporaryDirectory() as library:
        core = NativePI32(Path(library) / "verify_inner.so")
        for root, ns in ((primary, 1), (refined, 2)):
            info = json.loads((root / "report.json").read_bytes())
            if (
                info["schema"] != "oeal.p9.tracking.v1"
                or info["substeps"] != ns
                or info["table_sha256"] != TABLE_SHA
                or info["plan_sha256"] != digest(plan_dir / "plan.json")
                or tuple(info["arms"]) != ARMS
            ):
                raise ValueError("unexpected frozen experiment")
            keys = {(r["case"], r["arm"]) for r in info["runs"]}
            if keys != {(c, a) for c in CASES for a in ARMS} or len(info["runs"]) != 24:
                raise ValueError("missing or duplicated training/holdout/prior arm")
            campaigns[ns] = {}
            waveforms[ns] = {}
            for r in info["runs"]:
                name = r["case"] + "/" + r["arm"]
                data, g = load_trial(root, r, ns, field, field_zero, curves, core, upstream)
                campaigns[ns][name], waveforms[ns][name] = g, data
    conv = {}
    for name, a in waveforms[1].items():
        b = waveforms[2][name]
        n = min(len(a["tick"]), len(b["tick"]))
        maximum = {k: float(np.max(abs(a[k][:n] - b[k][:n]))) for k in LIMITS}
        fail = [k for k, v in LIMITS.items() if maximum[k] > v]
        event = campaigns[1][name]["status"] == campaigns[2][name]["status"]
        tick_delta = abs(len(a["tick"]) - len(b["tick"]))
        conv[name] = {
            "common_intervals": n - 1,
            "max_abs_difference": maximum,
            "exceeded": fail,
            "same_status": event,
            "same_tick": tick_delta == 0,
            "stop_tick_difference": tick_delta,
            "within_limits": bool(not fail and event and tick_delta <= 1),
            "joint_grade_agrees": campaigns[1][name]["joint"] == campaigns[2][name]["joint"],
        }
    return {
        "schema": "oeal.p9.tracking-verification.v1",
        "table_sha256": TABLE_SHA,
        "plan": plan,
        "global_minimum_torque_slope_nm_per_a": slope,
        "primary": campaigns[1],
        "refined": campaigns[2],
        "refinement_limits": LIMITS,
        "refinement": conv,
        "all_refinements_within_limits": all(v["within_limits"] for v in conv.values()),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("table", "primary", "refined", "output"):
        parser.add_argument("--" + key, required=True, type=Path)
    parser.add_argument("--plan", type=Path)
    parser.add_argument("--upstream", type=Path)
    args = parser.parse_args()
    plan = args.plan or args.primary.parent / "plan"
    report = audit(
        args.table,
        plan if plan.is_dir() else plan.parent,
        args.primary,
        args.refined,
        args.upstream or args.table.parent.parent / "upstream",
    )
    args.output.write_text(json.dumps(report, indent=2, allow_nan=False) + "\n")

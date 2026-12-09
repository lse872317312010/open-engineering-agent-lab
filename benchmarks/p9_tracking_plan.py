"""Screen signed mechanical speed references against the calibrated target FE torque map."""

import argparse
import csv
import hashlib
import json
import math
from pathlib import Path

import numpy as np
from p9_target_verify import DAMPING, INERTIA, TABLE_SHA, field_reader
from scipy.interpolate import CubicSpline

PROTOCOL = Path(__file__).with_name("assets") / "p9-tracking-protocol.json"
DESIGN = json.loads(PROTOCOL.read_bytes())
TS = DESIGN["period_s"]
Q = DESIGN["q_halfwidth_a"]
R = DESIGN["assumed_phase_resistance_ohm"]


def planned_cases():
    """Return the six fixed controller-evaluation cases in their declared order."""
    return [dict(c) for c in DESIGN["cases"]]


def historical_cases():
    return [dict(c) for c in DESIGN["prior_challenges"]]


def reference(case, t_s):
    """Mechanical theta [rad], speed [rad/s], acceleration [rad/s²], signed load and demand [Nm]."""
    t = np.asarray(t_s, dtype=float)
    if not np.isfinite(t).all() or np.any(t < 0):
        raise ValueError("reference clock must contain finite nonnegative times")
    sign = case["direction"]
    if sign not in (-1, 1):
        raise ValueError("direction must be signed")
    if case["partition"] == "historical":
        v, ramp = 2.0, 0.015
        u = np.minimum(t / ramp, 1.0)
        w = v * u
        a = np.where(t < ramp, v / ramp, 0.0)
        travel = v * ramp * u * u / 2 + v * np.maximum(t - ramp, 0.0)
        load = np.where(t >= 0.0075, case["load_magnitude_nm"], 0.0)
    else:
        v = case.get("speed_magnitude_rad_s", DESIGN["speed_magnitude_rad_s"])
        ramp = DESIGN["speed_ramp_s"]
        if not math.isfinite(v) or v <= 0:
            raise ValueError("speed magnitude must be positive and finite")
        u = np.minimum(t / ramp, 1.0)
        w = 0.5 * v * (1 - np.cos(np.pi * u))
        a = np.where(t < ramp, 0.5 * v * np.pi / ramp * np.sin(np.pi * u), 0.0)
        travel = 0.5 * v * ramp * (u - np.sin(np.pi * u) / np.pi) + v * np.maximum(t - ramp, 0.0)
        load_u = np.clip((t - DESIGN["load_onset_s"]) / DESIGN["load_rise_s"], 0.0, 1.0)
        load = 0.5 * case["load_magnitude_nm"] * (1 - np.cos(np.pi * load_u))
    w, a, load = sign * w, sign * a, sign * load
    theta = math.radians(case["initial_deg"]) + sign * travel
    return theta, w, a, load, INERTIA * a + DAMPING * w + load


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def extrema_angles(spline):
    """All isolated internal extrema of a 90-degree periodic piecewise cubic."""
    roots = spline.derivative().roots(extrapolate=False)
    return roots[np.isfinite(roots) & (roots >= 0) & (roots < 90)]


def corridor_extreme(spline, center, width, maximize):
    """Include endpoints and all stationary points in the interval, including across the seam."""
    operation = np.maximum if maximize else np.minimum
    answer = operation(spline((center - width) % 90), spline((center + width) % 90))
    for root in extrema_angles(spline):
        distance = (center - root + 45) % 90 - 45
        answer = np.where(abs(distance) <= width, operation(answer, spline(root)), answer)
    return answer


def torque_curves(field):
    knots = np.arange(91)
    values = []
    for q in (-Q, 0.0, Q):
        _, torque = field(np.deg2rad(knots), np.zeros(91), np.full(91, q))
        torque[0] = torque[-1] = 0.5 * (torque[0] + torque[-1])
        values.append(torque)
    slopes = []
    for diff in np.diff(values, axis=0):
        slope = CubicSpline(knots, diff / Q, bc_type="periodic")
        slopes.append(float(min(slope(np.r_[knots, extrema_angles(slope)]))))
    if min(slopes) <= 0:
        raise ValueError("torque at d=0 must rise with iq on each linear current segment")
    return tuple(CubicSpline(knots, x, bc_type="periodic") for x in values), slopes


def write_tsv(path, header, rows):
    with path.open("w", newline="") as stream:
        writer = csv.writer(stream, delimiter="\t")
        writer.writerow(header)
        writer.writerows(rows)


def inverse_current(required, low, zero, high):
    values = np.where(
        required < zero, Q * (required - zero) / (zero - low), Q * (required - zero) / (high - zero)
    )
    return np.where((required >= low) & (required <= high), values, np.nan)


def linkages(field, zero, theta, iq):
    flux = np.full(len(iq), np.nan + 1j * np.nan)
    valid = np.isfinite(iq)
    flux[valid] = field(theta[valid], np.zeros(np.count_nonzero(valid)), iq[valid])[0]
    phase = zero + 4 * theta
    current = 1j * iq * np.exp(1j * phase)
    return flux, current


def case_screen(case, field, zero, curves, table_sha, output):
    t = np.arange(round(DESIGN["duration_s"] / TS) + 1) * TS
    theta, w, a, load, req = reference(case, t)
    angle = np.rad2deg(theta)
    low, cog, high = (curve(angle % 90) for curve in curves)
    margin = np.minimum(req - low, high - req)
    width = DESIGN["angle_corridor_deg"]
    corridor_low = corridor_extreme(curves[0], angle, width, True)
    corridor_high = corridor_extreme(curves[2], angle, width, False)
    reserve = np.minimum(req - corridor_low, corridor_high - req)
    iq = inverse_current(req, low, cog, high)
    flux, current = linkages(field, zero, theta, iq)
    # In stationary alpha/beta, v=R i + dpsi/dt. A voltage is available only if both
    # current endpoints have physical inverse solutions inside the declared q-current range.
    vab = np.diff(flux) / TS + 0.5 * R * (current[1:] + current[:-1])
    volt = np.r_[abs(vab), np.nan]
    vcap = DESIGN["dc_floor_assumption_v"] / math.sqrt(3)
    start_flux = field(theta[:1], np.zeros(1), np.zeros(1))[0][0]
    start_v = (
        abs((flux[1] - start_flux) / TS + 0.5 * R * current[1]) if np.isfinite(iq[1]) else None
    )
    header = (
        "tick",
        "t_s",
        "theta_ref_rad",
        "speed_ref_rad_s",
        "accel_ref_rad_s2",
        "load_nm",
        "required_nm",
        "cogging_nm",
        "torque_low_nm",
        "torque_high_nm",
        "margin_nm",
        "corridor_low_nm",
        "corridor_high_nm",
        "corridor_margin_nm",
        "iq_ref_a",
        "voltage_to_next_v",
    )
    path = output / (case["key"] + ".tsv")
    arrays = (
        range(len(t)),
        t,
        theta,
        w,
        a,
        load,
        req,
        cog,
        low,
        high,
        margin,
        corridor_low,
        corridor_high,
        reserve,
        iq,
        volt,
    )
    write_tsv(
        path,
        header,
        ([v if np.isfinite(v) else "" for v in row] for row in zip(*arrays, strict=True)),
    )
    feasible = np.isfinite(iq)

    def max_known(values):
        finite = values[np.isfinite(values)]
        return float(np.max(finite)) if len(finite) else None

    return dict(
        **case,
        trace_path=path.name,
        trace_sha256=digest(path),
        reference_clocks=len(t),
        center_feasible_clocks=int(np.count_nonzero(feasible)),
        corridor_feasible_clocks=int(np.count_nonzero(reserve >= 0)),
        center_min_margin_nm=float(margin.min()),
        corridor_min_margin_nm=float(reserve.min()),
        corridor_worst_t_s=float(t[np.argmin(reserve)]),
        min_required_nm=float(req.min()),
        max_required_nm=float(req.max()),
        initial_zero_current_torque_nm=float(cog[0]),
        initial_zero_current_error_nm=float(cog[0] - req[0]),
        initial_required_iq_a=float(iq[0]) if feasible[0] else None,
        peak_abs_feasible_iq_a=max_known(abs(iq)),
        validated_voltage_intervals=int(np.isfinite(volt).sum()),
        peak_feasible_voltage_v=max_known(volt),
        over_planning_voltage_intervals=int(np.count_nonzero(volt > vcap)),
        first_interval_v_if_acquired_from_zero=start_v,
        assumed_available_voltage_v=vcap,
        initial_actual_current_a=0.0,
        initial_first_applied_voltage_v=0.0,
        field_table_sha256=table_sha,
    )


def scan_origins(curves, output):
    """Scan one full FE period for the two training-load commands, on 0.1-degree start grid."""
    t = np.arange(round(DESIGN["duration_s"] / TS) + 1) * TS
    starts = np.arange(900) / 10
    summary = []
    sectors = []
    with (output / "angle_scan.tsv").open("w", newline="") as stream:
        writer = csv.writer(stream, delimiter="\t")
        writer.writerow(("direction", "initial_deg", "center_min_margin_nm", "center_feasible"))
        for case in planned_cases()[:2]:
            theta, _, _, _, req = reference({**case, "initial_deg": 0.0}, t)
            phase = (starts[:, None] + np.rad2deg(theta)[None, :]) % 90
            margins = np.minimum(req - curves[0](phase), curves[2](phase) - req).min(axis=1)
            feasible = margins >= 0
            writer.writerows(
                (case["direction"], x, m, int(ok))
                for x, m, ok in zip(starts, margins, feasible, strict=True)
            )
            summary.append(
                dict(
                    direction=case["direction"],
                    feasible_starts=int(feasible.sum()),
                    total_starts=len(starts),
                )
            )
            edges = np.flatnonzero(np.diff(np.r_[False, feasible, False])).reshape(-1, 2)
            sectors.extend(
                dict(
                    direction=case["direction"],
                    start_deg=float(starts[i]),
                    end_deg=float(starts[j - 1]),
                )
                for i, j in edges
            )
    return dict(
        path="angle_scan.tsv",
        sha256=digest(output / "angle_scan.tsv"),
        rows=1800,
        step_deg=0.1,
        counts=summary,
        sampled_feasible_segments=sectors,
        load_magnitude_nm=planned_cases()[0]["load_magnitude_nm"],
    )


def run(table, output):
    zero, field = field_reader(table)
    curves, slopes = torque_curves(field)
    output.mkdir(parents=True, exist_ok=True)
    records = [
        case_screen(c, field, zero, curves, TABLE_SHA, output)
        for c in (*planned_cases(), *historical_cases())
    ]
    scan = scan_origins(curves, output)
    result = dict(
        schema="oeal.p9.tracking-plan.v1",
        field_table_sha256=TABLE_SHA,
        protocol_sha256=digest(PROTOCOL),
        protocol=DESIGN,
        cases=records,
        period_s=TS,
        duration_s=DESIGN["duration_s"],
        angle_corridor_deg=DESIGN["angle_corridor_deg"],
        positive_direction="increasing mechanical radians, positive speed and opposing signed load",
        assumed_phase_resistance_ohm=R,
        d_current_a=0.0,
        iq_range_a=[-Q, Q],
        minimum_segment_slopes_nm_per_a=slopes,
        dc_floor_assumption_v=DESIGN["dc_floor_assumption_v"],
        inertia_kg_m2=INERTIA,
        damping_nm_s_rad=DAMPING,
        angle_scan=scan,
        closed_loop_data_used=False,
        clock_count_note="601 endpoint clocks including 30 ms",
        voltage_method=(
            "Mean Faraday voltage from exact stator flux differences plus "
            "trapezoidal phase R i in stationary axes"
        ),
        angle_method=(
            "Continuous minimum across angle corridor at each of 601 time samples "
            "using extrema of periodic cubics"
        ),
        scope=(
            "Ideal torque allocation along requested motion. Initial conditions: zero current, "
            "one tick neutral duty, no preload."
        ),
    )
    (output / "plan.json").write_text(json.dumps(result, allow_nan=False, indent=2) + "\n")
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--table", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    run(args.table, args.output)

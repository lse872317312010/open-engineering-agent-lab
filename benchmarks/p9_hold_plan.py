"""Screen a finite-duration speed command against the existing SPMSM field and current bounds."""

import argparse
import json
from pathlib import Path

import numpy as np
from p9_target_verify import TABLE_SHA, field_reader
from p9_tracking_plan import (
    DESIGN,
    PROTOCOL,
    TS,
    Q,
    R,
    corridor_extreme,
    digest,
    extrema_angles,
    inverse_current,
    linkages,
    planned_cases,
    reference,
    torque_curves,
    write_tsv,
)

HOLD_PROTOCOL = Path(__file__).with_name("assets") / "p9-hold-protocol.json"
STUDY = json.loads(HOLD_PROTOCOL.read_bytes())
HORIZON = STUDY["horizon_s"]
WIDTH = STUDY["position_corridor_deg"]
RESERVE = STUDY["selection_reserve_nm"]
RAMP = DESIGN["speed_ramp_s"]


def operating_cases():
    by_id = {c["key"]: c for c in planned_cases()}
    return [by_id[key] for key in STUDY["cases"]]


def minimum_margin(curves, angles, case, speed):
    """Worst reserve at all ramp clocks and continuously throughout the constant-speed hold."""
    shape = (*np.shape(angles), 1)
    origin = np.reshape(angles, shape)
    spec = {**case, "initial_deg": 0.0, "speed_magnitude_rad_s": speed}
    times = np.arange(round(RAMP / TS) + 1) * TS
    theta, _, _, _, demand = reference(spec, times)
    center = origin + np.rad2deg(theta)
    lo = corridor_extreme(curves[0], center, WIDTH, True)
    hi = corridor_extreme(curves[2], center, WIDTH, False)
    ramp_margin = np.min(np.minimum(demand - lo, hi - demand), axis=-1)
    end = origin[..., 0] + np.rad2deg(reference(spec, [HORIZON])[0][0])
    start = center[..., -1]
    mid, width = (start + end) / 2, np.abs(start - end) / 2 + WIDTH
    hold_lo = corridor_extreme(curves[0], mid, width, True)
    hold_hi = corridor_extreme(curves[2], mid, width, False)
    return np.minimum(ramp_margin, np.minimum(demand[-1] - hold_lo, hold_hi - demand[-1]))


def path_evidence(case, speed, field, zero, curves):
    times = np.arange(round(HORIZON / TS) + 1) * TS
    theta, w, _, load, demand = reference({**case, "speed_magnitude_rad_s": speed}, times)
    angle = np.rad2deg(theta)
    lo, cog, hi = (c(angle % 90) for c in curves)
    robust_lo = corridor_extreme(curves[0], angle, WIDTH, True)
    robust_hi = corridor_extreme(curves[2], angle, WIDTH, False)
    margin = np.minimum(demand - robust_lo, robust_hi - demand)
    iq = inverse_current(demand, lo, cog, hi)
    flux, current = linkages(field, zero, theta, iq)
    mean_voltage = np.abs(np.diff(flux) / TS + R * (current[1:] + current[:-1]) / 2)
    indices = np.flatnonzero(np.minimum(demand - lo, hi - demand) < 0)
    finite = np.isfinite(mean_voltage)
    return dict(
        speed_rad_s=speed,
        minimum_reserve_nm=float(minimum_margin(curves, case["initial_deg"], case, speed)),
        first_center_deficit_ms=float(times[indices[0]] * 1000) if len(indices) else None,
        ending_angle_deg=float(angle[-1]),
        required_torque_range_nm=[float(demand.min()), float(demand.max())],
        finite_voltage_intervals=int(finite.sum()),
        peak_feasible_voltage_v=float(mean_voltage[finite].max()) if finite.any() else None,
        peak_iq_a=float(np.nanmax(abs(iq))) if np.isfinite(iq).any() else None,
    ), zip(times, angle, w, load, demand, lo, hi, robust_lo, robust_hi, margin, iq, strict=True)


def run(table, output):
    if digest(table) != TABLE_SHA:
        raise ValueError("wrong SPMSM_001 field table")
    output.mkdir(parents=True, exist_ok=True)
    zero, field = field_reader(table)
    curves, _ = torque_curves(field)
    speeds = STUDY["speeds_rad_s"]
    cases = operating_cases()
    scan = []
    for c in cases:
        margins = [float(minimum_margin(curves, c["initial_deg"], c, v)) for v in speeds]
        scan.append(dict(case=c, minimum_reserves_nm=margins))
    candidates = [
        v
        for i, v in enumerate(speeds)
        if all(row["minimum_reserves_nm"][i] >= RESERVE for row in scan)
    ]
    if not candidates:
        raise ValueError("no common candidate satisfies the preregistered reserve")
    selected = max(candidates)
    paths = []
    for case in cases:
        for speed in sorted({selected, speeds[-1]}):
            metrics, rows = path_evidence(case, speed, field, zero, curves)
            if speed == selected and (
                metrics["finite_voltage_intervals"] != round(HORIZON / TS)
                or metrics["peak_feasible_voltage_v"] > DESIGN["dc_floor_assumption_v"] / np.sqrt(3)
            ):
                raise ValueError("selected path fails the phase-voltage planning check")
            stem = f"{case['key']}-{speed:g}.tsv"
            write_tsv(
                output / stem,
                (
                    "t_s",
                    "angle_deg",
                    "speed_ref_rad_s",
                    "load_nm",
                    "demand_nm",
                    "low_nm",
                    "high_nm",
                    "corridor_low_nm",
                    "corridor_high_nm",
                    "corridor_margin_nm",
                    "iq_a",
                ),
                ([x if np.isfinite(x) else "" for x in row] for row in rows),
            )
            paths.append(dict(case=case["key"], **metrics, file=stem, sha256=digest(output / stem)))
    # Only starts inside the initial torque corridor can possibly pass. Store the grid class,
    # not a fabricated worst margin, for starts rejected by that inexpensive first test.
    angles = np.arange(round(90 / STUDY["start_grid_deg"])) * STUDY["start_grid_deg"]
    initial = np.minimum(
        -corridor_extreme(curves[0], angles, WIDTH, True),
        corridor_extreme(curves[2], angles, WIDTH, False),
    )
    grid = []
    for load in STUDY["map_loads_nm"]:
        for direction in (1, -1):
            case = {**cases[0], "direction": direction, "load_magnitude_nm": load}
            for speed in speeds:
                eligible = initial >= 0
                scores = np.full(len(angles), -1.0)
                scores[eligible] = minimum_margin(curves, angles[eligible], case, speed)
                labels = (scores >= 0).astype(int) + (scores >= RESERVE).astype(int)
                grid.append(
                    dict(
                        load_nm=load,
                        direction=direction,
                        speed_rad_s=speed,
                        labels="".join(map(str, labels)),
                        passed=int((labels == 2).sum()),
                    )
                )
    field_data = [
        dict(coefficients=c.c.tolist(), stationary_deg=extrema_angles(c).tolist()) for c in curves
    ]
    result = dict(
        schema="oeal.p9.hold-plan.v1",
        protocol=STUDY,
        field_sha256=TABLE_SHA,
        protocol_sha256=digest(HOLD_PROTOCOL),
        startup_protocol_sha256=digest(PROTOCOL),
        sample_s=TS,
        iq_limit_a=Q,
        start_ramp_s=RAMP,
        load_onset_s=DESIGN["load_onset_s"],
        load_rise_s=DESIGN["load_rise_s"],
        selected_speed_rad_s=selected,
        voltage_planning_limit_v=DESIGN["dc_floor_assumption_v"] / np.sqrt(3),
        scan=scan,
        paths=paths,
        grid=grid,
        torque_splines=field_data,
    )
    (output / "plan.json").write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
    return result


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--table", required=True, type=Path)
    cli.add_argument("--output", required=True, type=Path)
    args = cli.parse_args()
    run(args.table, args.output)

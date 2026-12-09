"""Bound the work and pointwise torque available across a complete cogging pitch."""

import argparse
import csv
import json
import math
from pathlib import Path

import numpy as np
from p9_target_verify import DAMPING, INERTIA, TABLE_SHA, field_reader
from p9_tracking_plan import Q, digest, torque_curves
from scipy.interpolate import PPoly


def periodic_primitive(curve, angle):
    primitive = curve.antiderivative()
    period = curve.x[-1] - curve.x[0]
    turns, local = np.divmod(angle - curve.x[0], period)
    return turns * (primitive(curve.x[-1]) - primitive(curve.x[0])) + primitive(local + curve.x[0])


def pitch_case(curves, start_deg, direction, load_nm, speed, pitch):
    """Integrate the optimistic directed torque without friction on a monotonic path."""
    if direction not in (-1, 1) or not all(map(math.isfinite, (start_deg, load_nm, speed, pitch))):
        raise ValueError("finite shaft inputs and signed direction required")
    if load_nm < 0 or speed < 0 or not 0 < pitch <= 90:
        raise ValueError("invalid opposing load, commanded speed or mechanical pitch")
    low, _, high = curves
    chosen = high if direction == 1 else low
    available = PPoly(direction * chosen.c.copy(), chosen.x, extrapolate="periodic")
    net = PPoly(available.c.copy(), available.x, extrapolate="periodic")
    net.c[-1] -= load_nm

    def work(x):
        return direction * np.deg2rad(
            periodic_primitive(net, start_deg + direction * x) - periodic_primitive(net, start_deg)
        )

    def in_segment(roots):
        progress = ((roots - start_deg) * direction) % 90
        return progress[np.isfinite(progress) & (progress <= pitch)]

    x = np.r_[0.0, pitch, in_segment(net.roots(extrapolate=False))]
    works = work(x)
    worst = int(np.argmin(works))
    energy = max(0.0, -float(works[worst]))
    command = direction * (load_nm + DAMPING * speed)
    # Compare a constant-speed request to both sides of the current-limited torque interval.
    edges = np.unique(
        np.concatenate(
            ([0.0, pitch], *(in_segment(c.solve(command, extrapolate=False)) for c in (low, high)))
        )
    )
    angle = (start_deg + direction * (edges[1:] + edges[:-1]) / 2) % 90
    length = float(np.sum(np.diff(edges)[(low(angle) <= command) & (command <= high(angle))]))
    critical = np.r_[
        0,
        pitch,
        in_segment(low.derivative().roots(extrapolate=False)),
        in_segment(high.derivative().roots(extrapolate=False)),
    ]
    angle = (start_deg + direction * critical) % 90
    reserve = float(np.min(np.minimum(command - low(angle), high(angle) - command)))
    xplot = np.unique(np.r_[np.linspace(0, pitch, 601), x, edges])
    angle = start_deg + direction * xplot
    rows = np.column_stack(
        [xplot, angle, low(angle % 90), high(angle % 90), np.full(len(angle), command), work(xplot)]
    )
    report = dict(
        start_deg=start_deg,
        direction=direction,
        load_nm=load_nm,
        tracking_speed_rad_s=speed,
        pitch_deg=pitch,
        energy_barrier_j=energy,
        critical_progress_deg=float(x[worst]),
        minimum_entry_rad_s=math.sqrt(2 * energy / INERTIA),
        full_pitch_net_work_j=float(work(pitch)),
        constant_speed_feasible_deg=length,
        minimum_torque_reserve_nm=reserve,
    )
    return report, rows


def run(table, geometry, protocol, output):
    if digest(table) != TABLE_SHA:
        raise ValueError("unexpected field table")
    if digest(geometry) != "beba1fd4ed50e8c1d13743209a7e345ecd21a0ee9e64960c22a08924511cea06":
        raise ValueError("unexpected public SPMSM_001 geometry revision")
    motor = json.loads(geometry.read_bytes())
    slots, poles = motor["stator"]["slot"]["Zs"], motor["rotor"]["slot"]["Zs"]
    if (slots, poles) != (12, 8) or motor["name"] != "SPMSM_001":
        raise ValueError("unexpected motor geometry")
    pitch = 360 / math.lcm(slots, poles)
    _, field = field_reader(table)
    curves, _ = torque_curves(field)
    output.mkdir(parents=True, exist_ok=True)
    config = json.loads(protocol.read_bytes())
    cases = []
    for c in config["pitch_cases"]:
        r, rows = pitch_case(
            curves,
            c["initial_deg"],
            c["direction"],
            c["load_magnitude_nm"],
            config["precision_speed_rad_s"],
            pitch,
        )
        dest = output / (c["key"] + ".tsv")
        with dest.open("w", newline="") as stream:
            w = csv.writer(stream, delimiter="\t")
            w.writerow(
                (
                    "progress_deg",
                    "angle_deg",
                    "torque_low_nm",
                    "torque_high_nm",
                    "constant_speed_demand_nm",
                    "directed_work_j",
                )
            )
            w.writerows(rows)
        cases.append(dict(**r, case=c["key"], trace=dest.name, trace_sha256=digest(dest)))
    d = dict(
        schema="oeal.p9.pitch-authority.v1",
        field_sha256=TABLE_SHA,
        geometry_sha256=digest(geometry),
        protocol_sha256=digest(protocol),
        slots=slots,
        rotor_poles=poles,
        pitch_deg=pitch,
        iq_limit_a=Q,
        id_a=0.0,
        inertia_kg_m2=INERTIA,
        damping_nm_s_rad=DAMPING,
        cases=cases,
        curves=[dict(coeff=c.c.tolist(), knots_deg=c.x.tolist()) for c in curves],
    )
    (output / "report.json").write_text(json.dumps(d, indent=2, allow_nan=False) + "\n")
    return d


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for k in ("table", "geometry", "protocol", "output"):
        parser.add_argument("--" + k, type=Path, required=True)
    a = parser.parse_args()
    run(a.table, a.geometry, a.protocol, a.output)

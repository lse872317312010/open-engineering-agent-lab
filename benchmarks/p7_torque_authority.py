"""Diagnose angle-dependent torque authority on an existing preview-slew drive run."""

import argparse
import csv
import hashlib
import json
from pathlib import Path

import numpy as np
from p7_cycle_envelope import AXIS, CycleEnvelope
from p7_slotted_reversal_report import logged_sample


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def current_range(torques, limit):
    endpoints = np.interp([-limit, 0, limit], AXIS, torques)
    return float(min(endpoints)), float(max(endpoints))


def audit(result_file, command_file, envelope_file):
    result = json.loads(result_file.read_text())
    if result.get("schema") != "oeal.cycle-trial.v1":
        raise ValueError("expected a completed cycle-wide result")
    case = result["config"]
    if (
        case["cycle_allocator"] != "preview-slew"
        or digest(envelope_file) != result["cycle_envelope_sha256"]
    ):
        raise ValueError("this audit requires preview-slew and the exact cycle envelope")
    env = CycleEnvelope(json.loads(envelope_file.read_text()))
    with command_file.open() as f:
        commands = list(csv.DictReader(f))
    samples = [r for r in result["rows"] if r["target_mnm"] is not None]
    if not samples or len(samples) != len(commands):
        raise ValueError("command and reverse request clocks differ")
    limit, bus = case["reference_current_limit_a"], case["dc_bus_v"]
    bw = case["controller_bandwidth_rad_s"]
    records = []
    for row, cmd in zip(samples, commands, strict=True):
        angle = float(cmd["preview_deg"])
        speed, resistance = float(cmd["speed_rad_s"]), float(cmd["resistance_ohm"])
        target = row["target_mnm"] / 1000
        transition = (float(cmd["anchor_q_a"]), 1 / bw)

        live, doubled = [
            env.command(angle, target, speed, v, limit, resistance, transition=transition)
            for v in (bus, 2 * bus)
        ]
        if (
            int(cmd["tick"]) != row["tick"]
            or cmd["status"] != live["status"]
            or row["lookup"] != live["status"]
        ):
            raise ValueError("command clock or feasibility result disagrees")
        logged = [float(cmd[k]) for k in ("min_nm", "max_nm", "applied_nm", "iq_a")]
        predicted = [live[k] for k in ("min_nm", "max_nm", "applied_nm", "iq_a")]
        if not np.allclose(logged, predicted, rtol=0, atol=1e-10) or not np.allclose(
            [row["preview_deg"], row["mapped_mnm"], row["min_torque_nm"], row["max_torque_nm"]],
            [angle, 1000 * logged[2], logged[0], logged[1]],
            rtol=0,
            atol=1e-8,
        ):
            raise ValueError("published trace does not reproduce the recorded envelope")
        torques = env.nodes(angle)[0][:, 0]
        lo, hi = current_range(torques, limit)
        current_only = lo - 1e-10 <= target <= hi + 1e-10
        feasible = live["status"] == "within"
        if feasible and not current_only:
            raise ValueError("the full constrained set must be contained in the current-only set")
        records.append(
            [
                row["tick"],
                row["end_ms"],
                angle,
                row["angle_deg"],
                target * 1000,
                lo * 1000,
                hi * 1000,
                live["min_nm"] * 1000,
                live["max_nm"] * 1000,
                live["applied_nm"] * 1000,
                row["mean_mnm"],
                torques[1] * 1000,
                live["iq_a"],
                int(current_only),
                int(feasible),
                int(doubled["status"] == "within"),
            ]
        )
    columns = (
        "tick end_ms preview_deg rotor_end_deg target_mnm current_min current_max "
        "live_min live_max "
        "mapped_mnm mean_mnm zero_mnm iq_ref_a current_ok live_ok doubled_bus_ok"
    ).split()
    a = np.asarray(records)
    alloc, residual = a[:, 9] - a[:, 4], a[:, 10] - a[:, 9]
    total = alloc + residual

    def rms(v):
        return float(np.sqrt(np.mean(v * v)))

    dwell = result["signals"]["dwell"]
    ticks = np.asarray(dwell["tick"])
    first = np.r_[0, np.flatnonzero(np.diff(ticks)) + 1]
    if not np.array_equal(ticks[first], np.arange(len(result["rows"]))):
        raise ValueError("incomplete dwell clock")
    duration = np.asarray(dwell["dwell_s"])
    torque = np.asarray(dwell["torque_nm"])
    start = logged_sample(command_file.parent / "field-start").torque_nm
    trapezoid = (np.r_[start, torque[:-1]] + torque) / 2
    mean = np.add.reduceat(duration * trapezoid, first) / np.add.reduceat(duration, first)
    if not np.allclose(1000 * mean, [r["mean_mnm"] for r in result["rows"]], atol=1e-7, rtol=0):
        raise ValueError("cycle mean torque and dwell integration disagree")
    peak = np.maximum.reduceat(np.max(np.abs([dwell[f"i_{p}_a"] for p in "abc"]), axis=0), first)

    stats = dict(
        n=len(records),
        phase_peak_a=float(peak.max()),
        over_1a=int((peak > 1).sum()),
        failed_checks=[k for k, passed in result["native_checks"].items() if not passed],
        current_ok=int(sum(a[:, 13])),
        live_ok=int(sum(a[:, 14])),
        doubled_bus_ok=int(sum(a[:, 15])),
        total_rms=rms(total),
        allocation_rms=rms(alloc),
        residual_rms=rms(residual),
        cross_mnm2=float(2 * np.mean(alloc * residual)),
    )
    # Select two opposite extreme misses and a point with the most current-only margin.
    margin = np.minimum(a[:, 4] - a[:, 5], a[:, 6] - a[:, 4])
    picks = dict(
        above=int(np.argmax(a[:, 5] - a[:, 4])),
        below=int(np.argmax(a[:, 4] - a[:, 6])),
        interior=int(np.argmax(margin)),
    )
    return dict(
        schema="oeal.torque-authority.v1",
        request=result["request"],
        columns=columns,
        rows=records,
        stats=stats,
        picks=picks,
        axis=[[i / 2, *list(1000 * env.nodes(i / 2)[0][:, 0])] for i in range(181)],
        hashes={
            k: digest(p)
            for k, p in (
                ("result", result_file),
                ("command", command_file),
                ("envelope", envelope_file),
            )
        },
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run", type=Path, help="output directory containing result.json and run/")
    parser.add_argument("envelope", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    report = audit(args.run / "result.json", args.run / "run/envelope-command.csv", args.envelope)
    args.output.write_text(json.dumps(report, allow_nan=False, separators=(",", ":")) + "\n")

"""Independently score sustained speed, verify sensor timing, and compare both PWM subdivisions."""

import argparse
import json
from pathlib import Path

import numpy as np
from p9_hold_experiment import read_wave
from p9_hold_plan import HOLD_PROTOCOL, HORIZON, STUDY, operating_cases
from p9_target_verify import PERIOD, TABLE_SHA, field_reader, stationary
from p9_tracking_plan import digest
from p9_tracking_verify import checked


def verify_sensor(bits, theta, speed, observed_angle, observed_speed):
    if bits is None:
        checked("ideal angular sample", observed_angle, theta)
        checked("ideal velocity sample", observed_speed, speed)
        return
    lsb = 2 * np.pi / 2**bits
    codes = np.rint(theta / lsb)
    checked("absolute angle code", observed_angle, np.mod(codes, 2**bits) * lsb)
    # Compare an independent least-squares derivative on the unwrapped codes. A constant
    # angular offset drops out and the true inter-sample motion here is below half a turn.
    if np.any(abs(np.diff(theta)) >= np.pi):
        raise ValueError("ambiguous encoder unwrap")
    max_n = STUDY["velocity_window_samples"]
    estimates = np.zeros(len(codes))
    for n in range(2, min(len(codes), max_n - 1) + 1):
        x = (np.arange(n) - (n - 1) / 2) * PERIOD
        estimates[n - 1] = np.dot(x, codes[:n] - codes[0]) * lsb / np.dot(x, x)
    if len(codes) >= max_n:
        x = (np.arange(max_n) - (max_n - 1) / 2) * PERIOD
        windows = np.lib.stride_tricks.sliding_window_view(codes, max_n)
        estimates[max_n - 1 :] = ((windows - windows[:, :1]) @ x) * lsb / np.dot(x, x)
    checked("encoder causal velocity", observed_speed, estimates, 1e-10)


def inspect(root, record, field, model_zero):
    key = record["key"]
    trace, edges = root / key / "trace.tsv.gz", root / key / "edges.npz"
    if digest(trace) != record["trace_sha256"] or digest(edges) != record["edges_sha256"]:
        raise ValueError(f"{key}: trace or switch evidence changed")
    rows = read_wave(trace)

    def col(name, start=0):
        return np.fromiter((float(row[name]) for row in rows[start:]), float)

    times = col("t_s")
    n = len(times) - 1
    checked("sample clock", times, np.arange(n + 1) * PERIOD)
    checked("sample count", col("tick"), np.arange(n + 1), 0)
    signed = record["speed_rad_s"] * record["direction"]
    wref = signed * (1 - np.cos(np.pi * np.minimum(times / 0.024, 1))) / 2
    checked("external speed reference", col("speed_ref_rad_s"), wref)
    phases = np.column_stack([col("i_" + p + "_a") for p in "abc"])
    theta, omega = col("theta_rad"), col("speed_rad_s")
    verify_sensor(
        record["bits"],
        theta[:-1],
        omega[:-1],
        col("encoder_angle_rad", 1),
        col("encoder_speed_rad_s", 1),
    )
    dq = stationary(phases) * np.exp(-1j * (model_zero + 4 * theta))
    flux, torque = field(theta, dq.real, dq.imag)
    checked("field torque", col("torque_nm"), torque)
    checked("field flux", col("flux_alpha_wb") + 1j * col("flux_beta_wb"), flux)
    with np.load(edges, allow_pickle=False) as e:
        start, end, tick = e["start_s"], e["end_s"], e["tick"]
        checked("switch continuity", start, np.r_[0.0, end[:-1]])
        if np.any(end <= start) or np.any((np.diff(tick) < 0) | (np.diff(tick) > 1)):
            raise ValueError("invalid switch interval clock")
        if record["substeps"] == 2:
            checked(
                "unchanged gates within split dwell", e["gate_bits"][::2], e["gate_bits"][1::2], 0
            )
            checked("half dwell duration", (end - start)[::2], (end - start)[1::2])
        idx = np.r_[np.flatnonzero(np.diff(tick)), len(tick) - 1][:n]
        checked("physical sample endpoint", end[idx], times[1:])
        iphase = np.column_stack([e["i" + p + "_a"] for p in "abc"])
        checked("physical phase currents", phases[1:], iphase[idx])
        checked("bus sample", col("bus_v", 1), e["bus_v"][idx])
        checked("temperature sample", col("winding_c", 1), e["winding_c"][idx])
        peak_a = np.max(abs(iphase))
        peak_v = max(col("bus_v")[0], np.max(e["bus_v"]))
    checked("peak current", record["peak_phase_a"], peak_a)
    checked("peak voltage", record["peak_bus_v"], peak_v)
    done = n == round(HORIZON / PERIOD) and record["status"] == "completed"
    good_physics = peak_a < STUDY["peak_phase_limit_a"] and peak_v <= STUDY["bus_limit_v"]
    band = abs(signed) * STUDY["relative_speed_band"]
    checked("relative tracking band", record["band_rad_s"], band)
    for group, start, result in (
        ("hold", STUDY["evaluation_after_s"], "passed"),
        ("steady", STUDY["settled_after_s"], "steady_pass"),
    ):
        errors = abs((omega - wref)[round(start / PERIOD) + 1 :])
        good = errors <= band
        if len(errors):
            checked("peak tracking error", record[group]["peak_error_rad_s"], errors.max())
        if (
            record[group]["in_band_samples"] != np.count_nonzero(good)
            or record[group]["observed_samples"] != len(errors)
            or record[result] != bool(done and good_physics and good.all())
        ):
            raise ValueError(f"{key}: sustained tracking grade differs")
    return np.column_stack([col(k) for k in STUDY["refinement_limits"]])


def audit(table, plan, primary, refined, transfer=None):
    design = json.loads(plan.read_bytes())
    if digest(table) != TABLE_SHA or design["protocol_sha256"] != digest(HOLD_PROTOCOL):
        raise ValueError("unexpected study inputs")
    model_zero, field = field_reader(table)
    reports = [json.loads((root / "report.json").read_bytes()) for root in (primary, refined)]
    indexed = [{r["key"]: r for r in report["runs"]} for report in reports]
    for report, group, steps in zip(reports, indexed, (1, 2), strict=True):
        if (
            report["substeps"] != steps
            or report["plan_sha256"] != digest(plan)
            or report["table_sha256"] != TABLE_SHA
            or len(group) != len(report["runs"])
        ):
            raise ValueError("incompatible result metadata")
    comparisons = []
    cases = operating_cases() if transfer is None else transfer["cases"]
    resolutions = STUDY["sensor_bits"] if transfer is None else [transfer["bits"]]
    for case in cases:
        variants = [("selected", bits, design["selected_speed_rad_s"]) for bits in resolutions]
        if case["key"].startswith("holdout_b_"):
            variants.append(("original", None, STUDY["speeds_rad_s"][-1]))
        for variant, bits, speed in variants:
            suffix = "ideal" if bits is None else f"enc{bits}"
            key = f"{case['key']}-{variant}-{suffix}"
            records = [idx[key] for idx in indexed]
            for step, record in enumerate(records, 1):
                if (
                    record["bits"] != bits
                    or record["speed_rad_s"] != speed
                    or record["direction"] != case["direction"]
                    or record["angle_deg"] != case["initial_deg"]
                    or record["load_nm"] != case["load_magnitude_nm"]
                    or record["substeps"] != step
                ):
                    raise ValueError("controller setup differs from study")
            a, b = (
                inspect(root, r, field, model_zero)
                for root, r in zip((primary, refined), records, strict=True)
            )
            n = min(len(a), len(b))
            peaks = dict(
                zip(
                    STUDY["refinement_limits"],
                    map(float, np.max(abs(a[:n] - b[:n]), axis=0)),
                    strict=True,
                )
            )
            same_stop = len(a) == len(b) and records[0]["status"] == records[1]["status"]
            same_grade = all(records[0][k] == records[1][k] for k in ("passed", "steady_pass"))
            exceeded = [k for k, v in peaks.items() if v > STUDY["refinement_limits"][k]]
            comparisons.append(
                dict(
                    key=key,
                    same_stop=same_stop,
                    same_grade=same_grade,
                    peaks=peaks,
                    exceeded=exceeded,
                    common_ms=(n - 1) * PERIOD * 1000,
                    within_limits=not exceeded and same_stop and same_grade,
                )
            )
    if any(len(group) != len(comparisons) for group in indexed):
        raise ValueError("unexpected study run")
    return dict(
        schema="oeal.p9.hold-audit.v1",
        plan_sha256=digest(plan),
        verified_runs=2 * len(comparisons),
        limits=STUDY["refinement_limits"],
        primary_sha256=digest(primary / "report.json"),
        refined_sha256=digest(refined / "report.json"),
        comparisons=comparisons,
    )


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    for k in ("table", "plan", "primary", "refined", "output"):
        cli.add_argument("--" + k, type=Path, required=True)
    args = cli.parse_args()
    report = audit(args.table, args.plan, args.primary, args.refined)
    args.output.write_text(json.dumps(report, indent=2, allow_nan=False) + "\n")

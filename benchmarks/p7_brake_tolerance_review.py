"""Audit measured and physical currents and compare braking with a matched zero-injection run."""

import argparse
import json
from pathlib import Path

import numpy as np
from p7_ripple_review import assess


def phase_currents(result):
    dwell = result["signals"]["dwell"]
    control = result["signals"]["control"]
    sensor = result["signals"]["sensor"]
    ticks = np.asarray(dwell["tick"], dtype=int)
    clock = np.arange(len(control["tick"]))
    if (
        not len(ticks)
        or not len(clock)
        or ticks[-1] != clock[-1]
        or not np.array_equal(control["tick"], clock)
        or not np.array_equal(ticks, dwell["tick"])
        or np.any(np.diff(ticks) < 0)
    ):
        raise ValueError("incomplete controller or sensor clock")
    starts = np.searchsorted(ticks, clock)
    if not np.array_equal(ticks[starts], clock) or not np.array_equal(
        control["tick"], sensor["tick"]
    ):
        raise ValueError("incomplete controller or sensor clock")
    abc = np.column_stack([dwell[f"i_{p}_a"] for p in "abc"])
    true = np.zeros((len(clock), 3))
    true[1:] = abc[starts[1:] - 1]
    angle = np.asarray(sensor["read_electrical_rad"])
    d, q = np.asarray(control["id_start_a"]), np.asarray(control["iq_start_a"])
    alpha = d * np.cos(angle) - q * np.sin(angle)
    beta = d * np.sin(angle) + q * np.cos(angle)
    read = np.column_stack(
        (alpha, -0.5 * alpha + np.sqrt(3) / 2 * beta, -0.5 * alpha - np.sqrt(3) / 2 * beta)
    )
    bridge = result["request"]["bridge"]
    residual = np.asarray(bridge["offset_abc_a"]) - bridge["zero_abc_a"]
    if not np.allclose(read - true, residual - residual.mean(), atol=1e-9, rtol=0):
        raise ValueError("sampled dq readback disagrees with physical current and zero calibration")
    row, phase = np.unravel_index(np.abs(abc).argmax(), abc.shape)
    tick = int(ticks[row])
    peaks = np.maximum.reduceat(np.abs(abc), starts, axis=0)
    over = np.flatnonzero(peaks.max(axis=1) > 1.0)
    limited = np.asarray(control["voltage_limited"], dtype=bool)
    metrics = dict(
        peak_a=float(abs(abc[row, phase])),
        peak_tick=tick,
        peak_phase="ABC"[phase],
        peak_time_ms=1000 * dwell["end_s"][row],
        peak_signed_a=float(abc[row, phase]),
        read_at_tick_start_a=float(read[tick, phase]),
        true_at_tick_start_a=float(true[tick, phase]),
        max_read_start_a=float(np.abs(read).max()),
        max_true_start_a=float(np.abs(true).max()),
        over_ticks=len(over),
        first_over_tick=int(over[0]) if len(over) else None,
        voltage_limited_ticks=int(limited.sum()),
        limited_before_peak=int(limited[: tick + 1].sum()),
        zero_residual_ma=(1000 * residual).tolist(),
    )
    trace = dict(
        limited=limited.astype(int).tolist(),
        start_ms=np.round(1000 * np.asarray(control["start_s"]), 6).tolist(),
    )
    for i, p in enumerate("abc"):
        for label, values in (("true", true), ("read", read), ("peak", peaks)):
            trace[f"{label}_{p}_a"] = np.round(values[:, i], 6).tolist()
    return metrics, trace


def review(candidate, baseline):
    result = assess(candidate, baseline)
    raw = json.loads(candidate.read_text())
    base = json.loads(baseline.read_text())
    metrics, trace = phase_currents(raw)
    original, base_trace = phase_currents(base)
    if not np.isclose(metrics["peak_a"], result["peak_a"], atol=1e-12, rtol=0):
        raise ValueError("phase audit and braking report disagree")
    trace.update(result.pop("trace"))
    trace["base_peak_a"] = np.max([base_trace[f"peak_{p}_a"] for p in "abc"], axis=0).tolist()
    trace["base_torque_mnm"] = [round(r["mean_mnm"], 3) for r in base["rows"]]
    result.update(
        schema="oeal.brake-tolerance.v1",
        sample=metrics,
        baseline_sample=original,
        baseline_request=base["request"],
        trace=trace,
    )
    return result


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for key in ("candidate", "baseline", "output"):
        p.add_argument(key, type=Path)
    a = p.parse_args()
    a.output.write_text(json.dumps(review(a.candidate, a.baseline), allow_nan=False) + "\n")

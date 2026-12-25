"""Independent acceptance metrics calculated from sampled arrays."""

import math

import numpy as np


def _is_tick_clock(times, step_tick, step_time_s):
    """Match an entire zero-based clock exactly, without rounding observations."""
    if times[0] != 0:
        return False
    period = float(times[1])
    # 13 * 50e-6 and 13 / 20000 encode the same tick one ULP apart.
    # Only admit the rate form when it recovers the exact period.
    rate = round(1.0 / period, 0)
    by_rate = rate > 0 and 1.0 / rate == period
    if step_time_s != step_tick * period and not (by_rate and step_time_s == step_tick / rate):
        return False
    ticks = np.arange(len(times))
    return np.array_equal(times, ticks * period) or (
        by_rate and np.array_equal(times, ticks / rate)
    )


def current_step_metrics(samples, step_time_s, target_a, voltage_limit_v):
    data = np.asarray(samples, dtype=float)
    if data.ndim != 2 or data.shape[1] != 13 or not np.all(np.isfinite(data)):
        raise ValueError("expected finite FOC trace with 13 columns")
    if len(data) < 2 or np.any(np.diff(data[:, 0]) <= 0):
        raise ValueError("time samples must strictly increase")
    if not all(math.isfinite(x) for x in (step_time_s, target_a, voltage_limit_v)):
        raise ValueError("metric parameters must be finite")
    if target_a == 0 or voltage_limit_v <= 0:
        raise ValueError("nonzero target and positive voltage limit required")
    active = data[data[:, 0] >= step_time_s - 1e-14]
    if len(active) < 2:
        raise ValueError("step has insufficient samples")
    tail = active[-max(2, len(active) // 10):]
    error = np.abs(active[:, 2] - target_a)
    bad = np.flatnonzero(error > 0.02 * abs(target_a))
    settled_index = int(bad[-1] + 1) if bad.size else 0
    if settled_index == len(active):
        settling = None
    elif _is_tick_clock(data[:, 0], len(data) - len(active), step_time_s):
        # On this clock t[k + j] - t[k] is t[j]. Subtraction can round a
        # 100-tick interval one ULP above the inclusive 5 ms limit.
        settling = float(data[settled_index, 0])
    else:
        settling = float(active[settled_index, 0] - step_time_s)
    # Last sample is the state endpoint, not a new control action.
    intervals = np.diff(data[:, 0])
    return {
        "steady_error_a": float(abs(tail[:, 2].mean() - target_a)),
        "overshoot_a": float(max(
            0, (math.copysign(1, target_a) * active[:, 2]).max() - abs(target_a),
        )),
        "settling_time_s": settling,
        "peak_abs_id_a": float(np.abs(active[:, 1]).max()),
        "voltage_violation_count": int(np.count_nonzero(
            np.hypot(data[:-1, 5], data[:-1, 6]) > voltage_limit_v + 1e-10
        )),
        "saturation_duration_s": float(np.sum(intervals * data[:-1, 12])),
    }


def b1_passes(metrics):
    return (
        metrics["steady_error_a"] <= 0.05
        and metrics["overshoot_a"] <= 0.5
        and metrics["settling_time_s"] is not None
        and metrics["settling_time_s"] <= 0.005
        and metrics["voltage_violation_count"] == 0
    )

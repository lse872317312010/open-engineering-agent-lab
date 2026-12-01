"""Check the mean controller from sampled encoder/current traces with offline window integration."""

import csv
import json
import math

import numpy as np
from p7_cycle_envelope import AXIS, CycleEnvelope
from p7_local_field_table import sha


def records(path):
    with path.open() as stream:
        return list(csv.DictReader(stream))


def crossing(a, t, v, index, edge):
    if a[index] == edge:
        return t[index], v[index]
    f = (edge - a[index - 1]) / (a[index] - a[index - 1])
    return t[index - 1] + f * (t[index] - t[index - 1]), v[index - 1] + f * (
        v[index] - v[index - 1]
    )


def replay_mean(root, path, case, control, *, envelope_sha256=None):
    if envelope_sha256 is None:
        envelope_sha256 = json.loads((root / "summary.json").read_text())["cycle_envelope_sha256"]
    if envelope_sha256 != sha(path):
        raise ValueError("period-mean model hash mismatch")
    env = CycleEnvelope(json.loads(path.read_text()))
    sensor = records(root / "sensor-angle.csv")
    obs = records(root / "mean-command.csv")
    n = len(control)
    active = np.full(n, float(case["iq_schedule"][0][1]))
    for tick, q in case["iq_schedule"]:
        active[tick:] = q
    ix = np.flatnonzero(active < 0)
    if [int(row["tick"]) for row in obs] != ix.tolist() or len(sensor) != n:
        raise ValueError("incomplete mean observer clock")
    estimate = np.zeros(n)
    angle = np.array([float(r["read_mechanical_deg"]) for r in sensor])
    for tick, row in zip(ix, obs, strict=True):
        q = control["iq_start_a"][tick]
        estimate[tick] = np.interp(q, AXIS, env.nodes(angle[tick])[0][:, 0])
        if (
            abs(angle[tick] - float(row["angle_deg"])) > 1e-10
            or abs(estimate[tick] - float(row["estimated_nm"])) > 1e-10
            or int(row["clipped_sample"]) != int(abs(q) > 1)
        ):
            raise ValueError("sampled angle/current disagrees with torque observer")
    means = np.mean([env.nodes(a / 2)[0][:, 0] for a in range(180)], axis=0)
    limit = case["reference_current_limit_a"]
    target = case["reverse_torque_map"]["target_torque_nm"]
    initial = float(np.clip(np.interp(target, means, AXIS), -limit, limit))
    ref = active.copy()
    event_path = root / "mean-update.csv"
    logged = records(event_path) if event_path.exists() else []
    expected = []
    for interval in np.split(ix, np.flatnonzero(np.diff(ix) != 1) + 1):
        if not len(interval):
            continue
        q = initial
        for part in np.split(interval, np.flatnonzero(np.diff(angle[interval]) < 0) + 1):
            a = angle[part]
            t = part * case["sample_period_s"]
            v = estimate[part]
            ref[part] = q
            for sector in range(math.ceil(a[0] / 15), math.floor(a[-1] / 15)):
                lo, hi = sector * 15, (sector + 1) * 15
                # Use the first sample on a plateau to mark the time of an angular crossing.
                left, right = np.searchsorted(a, [lo, hi])

                t0, y0 = crossing(a, t, v, left, lo)
                t1, y1 = crossing(a, t, v, right, hi)
                inner = (t > t0) & (t < t1)
                mean = np.trapezoid(np.r_[y0, v[inner], y1], np.r_[t0, t[inner], t1]) / (t1 - t0)
                if "mean_bias" in case:
                    mean -= case["mean_bias"]["bias_nm"][(hi % 90) // 15]
                k = int(q >= 0)
                q = float(
                    np.clip(
                        q
                        + case["mean_feedback_gain"] * (target - mean) / (means[k + 1] - means[k]),
                        -limit,
                        limit,
                    )
                )
                ref[part[right:]] = q
                expected.append([part[right], hi, t1, mean, q])
    measured = [
        [
            float(r[k])
            for k in ("tick", "end_deg", "crossing_s", "estimated_mean_nm", "iq_reference_a")
        ]
        for r in logged
    ]
    if len(expected) != len(measured) or not np.allclose(expected, measured, atol=1e-10, rtol=0):
        raise ValueError("offline window integral disagrees with a controller update")
    if case.get("ripple_amplitude_a", 0):
        # Six cogging periods occupy the 90-degree transform record.
        zero = [env.nodes(i / 2)[0][1, 0] for i in range(180)]
        coefficient = np.fft.rfft(zero)[6] * (2 / 180)
        shape = np.zeros(len(ix))
        if abs(coefficient) >= 1e-9:
            phase = np.deg2rad(24 * (angle[ix] % 15))
            shape = np.real(coefficient * np.exp(1j * phase)) / abs(coefficient)
        amplitude = np.minimum(case["ripple_amplitude_a"], limit - np.abs(ref[ix]))
        injection = -amplitude * shape
        if not np.allclose(ref[ix], [float(r["iq_base_a"]) for r in obs], atol=1e-10, rtol=0):
            raise ValueError("period base reference disagrees with independent window replay")
        if not np.allclose(injection, [float(r["injection_a"]) for r in obs], atol=1e-10, rtol=0):
            raise ValueError("encoder-phase injection disagrees with Fourier replay")
        ref[ix] += injection
    if case.get("brake_ramp_ms", 0):
        for interval in np.split(ix, np.flatnonzero(np.diff(ix) != 1) + 1):
            if len(interval):
                elapsed_ms = (interval - interval[0]) * case["sample_period_s"] * 1000
                ref[interval] *= np.clip(elapsed_ms / case["brake_ramp_ms"], 0, 1)
    if case.get("impulse_gain_a_per_nms", 0):
        ticks = np.arange(n)
        old = np.maximum(0, ticks - 5)
        theta = np.deg2rad(angle)
        ts = case["sample_period_s"]
        speed = (theta - theta[old]) / (ts * np.maximum(1, ticks - old))
        load = np.zeros(n)
        for tick, value in case["load_schedule"]:
            load[tick:] = value * case.get("impulse_load_scale", 1.0)
        integral = np.r_[0, np.cumsum(load[:-1] * ts)]
        valid = ix[ix > 0]
        file = root / "impulse-control.csv"
        logged = records(file) if file.exists() else []
        if [int(row["tick"]) for row in logged] != valid.tolist():
            raise ValueError("incomplete impulse feedback clock")
        expected_rows = []
        for part in np.split(valid, np.flatnonzero(np.diff(valid) != 1) + 1):
            if not len(part):
                continue
            start = part[0]
            elapsed = (part - start) * ts
            est = (
                case["rotor_inertia_kg_m2"] * (speed[part] - speed[start])
                + integral[part]
                - integral[start]
                + case["viscous_damping_nm_per_rad_s"] * (theta[part] - theta[start])
            )
            request = elapsed * target
            raw = case["impulse_gain_a_per_nms"] * (request - est)
            cap = case.get("impulse_trim_limit_a", 0.20)
            trim = np.clip(raw, -cap, cap)
            if case.get("brake_ramp_ms", 0):
                trim *= np.minimum(1, elapsed * 1000 / case["brake_ramp_ms"])
            trim[elapsed < case.get("impulse_enable_ms", 0) / 1000] = 0
            base = ref[part].copy()
            ref[part] = np.clip(base + trim, -limit, limit)
            expected_rows.extend(
                np.column_stack(
                    (part * ts, speed[part], est, request, base, raw, ref[part] - base, ref[part])
                )
            )
        keys = (
            "time_s",
            "speed_read_rad_s",
            "impulse_est_nms",
            "impulse_ref_nms",
            "base_a",
            "trim_requested_a",
            "trim_applied_a",
            "command_a",
        )
        actual = [[float(row[k]) for k in keys] for row in logged]
        if not np.allclose(expected_rows, actual, atol=1e-9, rtol=0):
            raise ValueError("encoder impulse audit disagrees with the applied controller")
    if not np.allclose(ref[ix], [float(r["iq_reference_a"]) for r in obs], atol=1e-10, rtol=0):
        raise ValueError("period-mean reference differs from independently integrated windows")
    return ref

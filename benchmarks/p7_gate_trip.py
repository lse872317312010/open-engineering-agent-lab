"""Integrate a latched diode bridge after a sampled overcurrent trip."""

import argparse
import itertools
import json
from pathlib import Path

import numpy as np
from p7_brake_tolerance_review import phase_currents
from p7_cycle_plant import CyclePlant
from p7_live_coupling import MotorState
from p7_local_field_table import sha
from scipy.optimize import root

from oeal.transforms import clarke

# 1: positive motor current through lower diode; -1: upper diode; 0: floating.
MODES = [m for m in itertools.product((-1, 0, 1), repeat=3) if 1 in m and -1 in m]


def detection(read, threshold, consecutive):
    if (
        not np.isfinite(threshold)
        or threshold <= 0
        or type(consecutive) is not int
        or consecutive < 1
    ):
        raise ValueError("use positive trip threshold and sample count")
    count = 0
    for tick, amps in enumerate(read):
        count = count + 1 if max(abs(amps)) >= threshold else 0
        if count == consecutive:
            return tick
    return None


def diode_step(state, dt, plant, case, resistance, load, previous_mode):
    """Implicit endpoint diode constraints, trapezoidal copper drop and mechanical momentum."""
    old = state.field.current_abc_a
    old_flux = state.field.flux_abc_wb
    speed = state.speed_rad_s
    inertia = case["rotor_inertia_kg_m2"]
    drag = case["viscous_damping_nm_per_rad_s"]
    lower = -case["bridge"]["diode_drop_v"]
    upper = case["dc_bus_v"] - lower
    phase_sign = tuple(int(x) for x in np.sign(old))
    modes = list(dict.fromkeys([previous_mode, phase_sign, (0, 0, 0), *MODES]))
    for mode in modes:
        if mode != (0, 0, 0) and mode not in MODES:
            continue
        active = np.flatnonzero(mode)
        rails = np.where(np.array(mode) > 0, lower, upper)

        def evaluate(z, active=active, rails=rails):
            amps = np.zeros(3)
            if len(active):
                amps[active[:-1]] = z[:-1]
                amps[active[-1]] = -sum(z[:-1])
            ab = np.asarray(clarke(*amps)[:2])
            theta = state.theta_rad + dt * (speed + z[-1]) / 2
            sample = plant.sample(ab, theta)
            emf = (sample.flux_abc_wb - old_flux) / dt + resistance * (amps + old) / 2
            force = sample.torque_nm + state.field.torque_nm - 2 * load - drag * (z[-1] + speed)
            motion = z[-1] - speed - dt * force / (2 * inertia)
            errors = (
                (emf[active[:-1]] - emf[active[-1]] - rails[active[:-1]] + rails[active[-1]])
                if len(active)
                else []
            )
            return np.r_[errors, motion], MotorState(ab, theta, float(z[-1]), sample), emf

        start = np.r_[old[active[:-1]], speed]
        try:
            solved = root(lambda z: evaluate(z)[0], start, tol=1e-10)
            error, nxt, emf = evaluate(solved.x)
        except ValueError as exc:
            if "outside characterized range" in str(exc):
                continue
            raise
        if np.max(np.abs(error)) > 1e-7 or not np.all(np.isfinite(error)):
            continue
        amps = nxt.field.current_abc_a
        offset = (
            rails[active[0]] - emf[active[0]]
            if len(active)
            else (lower + upper - max(emf) - min(emf)) / 2
        )
        pole = emf + offset
        if (
            np.min(np.array(mode) * amps) < -1e-9
            or min(pole) < lower - 1e-7
            or max(pole) > upper + 1e-7
        ):
            continue
        return nxt, mode, pole
    raise ValueError("no admissible diode state inside the characterized field table")


def simulate(result, plant, threshold, delay, consecutive, dt_us, duration_ms, *, dc_link=None):
    if (
        type(delay) is not int
        or delay < 0
        or min(dt_us, duration_ms) <= 0
        or not np.isfinite([dt_us, duration_ms]).all()
    ):
        raise ValueError("invalid trip delay or integration interval")
    case = result["config"]
    dwell = result["signals"]["dwell"]
    sensor = result["signals"]["sensor"]
    # Verify feedback against physical currents; detect on full-precision dq samples.
    phase_currents(result)
    angle = np.asarray(sensor["read_electrical_rad"])
    d, q = np.asarray(sensor["id_read_a"]), np.asarray(sensor["iq_read_a"])
    control = result["signals"]["control"]
    if not (np.array_equal(d, control["id_start_a"]) and np.array_equal(q, control["iq_start_a"])):
        raise ValueError("sensor and controller disagree about sampled dq currents")
    alpha, beta = d * np.cos(angle) - q * np.sin(angle), d * np.sin(angle) + q * np.cos(angle)
    read = np.array(
        (alpha, -alpha / 2 + np.sqrt(3) * beta / 2, -alpha / 2 - np.sqrt(3) * beta / 2)
    ).T
    hit = detection(read, threshold, consecutive)
    ts = case["sample_period_s"]
    tick = None if hit is None else hit + delay
    times = np.asarray(dwell["end_s"])
    current = np.array([dwell[f"i_{p}_a"] for p in "abc"]).T
    limit = np.flatnonzero(np.abs(current).max(axis=1) > 1)
    n = len(read)
    record = dict(
        threshold_a=threshold,
        delay_ticks=delay,
        consecutive=consecutive,
        dt_us=dt_us,
        detect_tick=hit,
        off_tick=tick if tick is not None and tick < n else None,
        off_ms=None,
        first_baseline_over_ms=float(times[limit[0]] * 1000) if len(limit) else None,
        baseline_peak_a=float(np.abs(current).max()),
        samples=[],
        duration_ms=duration_ms,
    )
    if tick is None or tick >= n:
        return record | dict(peak_a=record["baseline_peak_a"], end_ms=times[-1] * 1000)
    idx = max(0, np.searchsorted(dwell["tick"], tick) - 1)
    if tick:
        now = float(times[idx])
        if abs(now - tick * ts) > 1e-10:
            raise ValueError("gate cutoff is not at the logged PWM boundary")
        abc = current[idx]
        theta = dwell["theta_rad"][idx]
        speed = dwell["speed_rad_s"][idx]
    else:
        now = 0.0
        abc = np.zeros(3)
        theta = case["initial_theta_mechanical_rad"]
        speed = case["initial_speed_rad_s"]
    ab = np.array(clarke(*abc)[:2])
    state = MotorState(ab, theta, speed, plant.sample(ab, theta))
    if tick and not np.allclose(
        state.flux_ab_wb,
        [dwell["flux_alpha_wb"][idx], dwell["flux_beta_wb"][idx]],
        atol=1e-9,
        rtol=0,
    ):
        raise ValueError("source flux and shutdown plant disagree")
    record.update(
        off_ms=1000 * now,
        off_current_a=abc.tolist(),
        pre_peak_a=float(np.abs(current[: idx + 1]).max()) if tick else 0.0,
    )
    record["samples"].append(
        dict(
            t_ms=1000 * now,
            abc_a=abc.tolist(),
            speed=state.speed_rad_s,
            torque_nm=state.field.torque_nm,
            mode=None,
            pole_v=None,
        )
    )
    count = round(duration_ms * 1000 / dt_us)
    if count < 1 or not np.isclose(count * dt_us, duration_ms * 1000, atol=1e-9, rtol=0):
        raise ValueError("duration must be a whole number of integration steps")
    schedule = iter((t * ts, v) for t, v in case["load_schedule"] if t * ts > now + 1e-12)
    pending = next(schedule, None)
    load = next(v for t, v in reversed(case["load_schedule"]) if t <= tick)
    mode = (0, 0, 0)
    bridge_step = diode_step if dc_link is None else dc_link.step
    if dc_link is not None:
        record["samples"][0].update(dc_link.initialize(case["dc_bus_v"], abc))
    for step in range(count):
        start = now + step * dt_us * 1e-6
        if pending and pending[0] <= start + 1e-12:
            load = pending[1]
            pending = next(schedule, None)
        if pending and pending[0] < start + dt_us * 1e-6 - 1e-12:
            raise ValueError("align time step with the load change")
        state, mode, poles = bridge_step(
            state, dt_us * 1e-6, plant, case, dwell["resistance_ohm"][idx], load, mode
        )
        record["samples"].append(
            dict(
                t_ms=1000 * (start + dt_us * 1e-6),
                abc_a=state.field.current_abc_a.tolist(),
                speed=state.speed_rad_s,
                torque_nm=state.field.torque_nm,
                mode=mode,
                pole_v=poles.tolist(),
            )
        )
        if dc_link is not None:
            record["samples"][-1].update(dc_link.sample)
    after = np.max(np.abs([s["abc_a"] for s in record["samples"]]), axis=1)
    record.update(
        post_peak_a=float(max(after)),
        peak_a=max(record["pre_peak_a"], float(max(after))),
        end_ms=record["samples"][-1]["t_ms"],
        end_current_a=float(after[-1]),
    )
    return record


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("result", "field_table", "output"):
        p.add_argument(name, type=Path)
    p.add_argument("--threshold", type=float, default=0.95)
    p.add_argument("--delay-ticks", type=int, default=1)
    p.add_argument("--consecutive", type=int, default=1)
    p.add_argument("--step-us", type=float, default=5.0)
    p.add_argument("--duration-ms", type=float, default=2.0)
    a = p.parse_args()
    r = json.loads(a.result.read_text())
    digest = sha(a.field_table)
    if digest != r["table_sha256"]:
        raise ValueError("protection replay requires the source field table")
    plant = CyclePlant(a.field_table, json.loads(a.field_table.read_text())["electrical_zero_rad"])
    data = simulate(r, plant, a.threshold, a.delay_ticks, a.consecutive, a.step_us, a.duration_ms)
    data.update(
        schema="oeal.gate-trip.v1",
        request=r["request"],
        source_sha256=sha(a.result),
        table_sha256=digest,
    )
    a.output.write_text(json.dumps(data, allow_nan=False) + "\n")


if __name__ == "__main__":
    main()

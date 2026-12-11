"""Frozen SPMSM mechanism study; always retain failing observation fits."""

import argparse
import cmath
import itertools
import json
import math
import platform
from pathlib import Path
from typing import NamedTuple

import numpy as np
import scipy
from motulator.common.model import CarrierComparison
from scipy.integrate import solve_ivp

from oeal.transforms import clarke, inverse_clarke

SCALES = np.array([1.0, 1e-3, 1e-2])
WARMUP_S = .020
SCORE_S = .100
EDGES_S = np.array([150., -150., 75.]) * 1e-9
PATH_OHM = .050
FIELDS = ("i_start", "i_end", "i_mean", "theta_delta", "u_cmd", "u_edge", "u_terminal")
STATES = {
    flags: complex(*clarke(*flags)[:2]) for flags in itertools.product((0, 1), repeat=3)
}
MECHANISM_MAX_PERCENT = .05
TRAPEZOID_MAX_PERCENT = 3.
BASE = "6709e916ba91ad9fc2a3cecf027d9e4dd398584d"
MOTULATOR = "2ffbf1ae52d5fadcdffd85d10c80dd15fd2e39fa"


class Motor(NamedTuple):
    name: str
    rpm: float
    pp: int
    pwm_hz: int
    bus: float
    resistance: float
    inductance: float
    flux: float
    iq: float

    @property
    def omega(self):
        return math.tau * self.rpm * self.pp / 60


MOTORS = (
    Motor("paper_500", 500, 4, 4000, 400, .64, .0055, .142, 4 / (1.5 * 4 * .142)),
    Motor("paper_2000", 2000, 4, 4000, 400, .64, .0055, .142, 4 / (1.5 * 4 * .142)),
    Motor("48v_forward", 7000, 10, 100000, 48, .30, .0008, .003, 1.),
    Motor("48v_reverse", -7000, 10, 100000, 48, .30, .0008, .003, 1.),
)


def initial_command(motor, t_center, amp):
    """Continuous sinusoidal feedforward sampled at each carrier's center."""
    frequency = math.tau * 10
    current = complex(amp * math.sin(frequency * t_center), motor.iq)
    slope = amp * frequency * math.cos(frequency * t_center)
    voltage = (motor.resistance * current
               + motor.inductance * (slope + 1j * motor.omega * current)
               + 1j * motor.omega * motor.flux)
    return voltage * cmath.exp(1j * motor.omega * t_center)


def pulse_intervals(carrier, h, duties, half, shifts):
    times, states, _ = carrier(h, duties)
    on = np.asarray(times) @ np.asarray(states)
    native = h - on if half == 0 else on
    moved = native + shifts
    if np.min(moved) <= 0 or np.max(moved) >= h:
        raise ValueError("perturbed edge crossed a half-carrier boundary")
    order = np.argsort(moved, kind="stable")
    state = [half] * 3
    last = 0.
    for phase in order:
        x = float(moved[phase])
        if x > last:
            yield x - last, tuple(state)
        state[phase] = 1 - state[phase]
        last = x
    yield h - last, tuple(state)


def zoh_segment(i, t, dt, v, m, path):
    """Exact stationary linear SPMSM state and integral on one bridge state."""
    r = m.resistance + path
    a = r / m.inductance
    w = m.omega
    c = -1j * w * m.flux / (r + 1j * w * m.inductance)
    initial_ac = c * cmath.exp(1j * w * t)
    dc = v / r
    residual = i - dc - initial_ac
    decay = math.exp(-a * dt)
    rotation = cmath.exp(1j * w * dt)
    int_decay = -math.expm1(-a * dt) / a
    int_rotation = dt * cmath.exp(.5j * w * dt) * np.sinc(w * dt / math.tau)
    return dc + initial_ac * rotation + residual * decay, (
        dc * dt + initial_ac * int_rotation + residual * int_decay
    )


def audit_event(i, t, dt, v, m, path, expected, expected_area):
    def rhs(relative_t, state):
        emf = 1j * m.omega * m.flux * cmath.exp(1j * m.omega * (t + relative_t))
        return [(v - (m.resistance + path) * state[0] - emf) / m.inductance, state[0]]

    ode = solve_ivp(rhs, (0, dt), [i, 0j], method="DOP853", rtol=2e-12, atol=1e-14)
    if not ode.success:
        raise RuntimeError(ode.message)
    return abs(ode.y[0, -1] - expected), abs(ode.y[1, -1] - expected_area)


def simulate(motor, amp, shifts, path):
    period = 1 / motor.pwm_hz
    h = period / 2
    warm = round(WARMUP_S * motor.pwm_hz)
    n = round(SCORE_S * motor.pwm_hz)
    i = 1j * motor.iq
    pwm = CarrierComparison()
    data = np.zeros((n, 2, len(FIELDS)), dtype=complex)
    events = np.zeros((n, 2, 4, 4))
    max_i_err = max_area_err = 0.
    for k in range(warm + n):
        cmd = initial_command(motor, (k + .5) * period, amp)
        abc = np.array(inverse_clarke(cmd.real, cmd.imag))
        common = (abc.max() + abc.min()) / 2
        d = .5 + (abc - common) / motor.bus
        if not ((d > 0) & (d < 1)).all():
            raise ValueError("command left linear PWM range")
        for half in (0, 1):
            left = (k + half / 2) * period
            i_start = i
            segment_t = left
            volt_area = current_area = 0j
            for j, (dt, state) in enumerate(pulse_intervals(pwm, h, d, half, shifts)):
                v = motor.bus * STATES[state]
                i_next, area = zoh_segment(i, segment_t, dt, v, motor, path)
                if k in (warm, warm + n // 3, warm + n - 1):
                    a, b = audit_event(i, segment_t, dt, v, motor, path, i_next, area)
                    max_i_err, max_area_err = max(max_i_err, a), max(max_area_err, b)
                if k >= warm:
                    events[k - warm, half, j] = [dt, *state]
                i = i_next
                segment_t += dt
                volt_area += v * dt
                current_area += area
            if k >= warm:
                data[k - warm, half] = (
                    i_start, i, current_area / h,
                    cmath.exp(1j * motor.omega * (left + h))
                    - cmath.exp(1j * motor.omega * left),
                    cmd, volt_area / h, (volt_area - path * current_area) / h,
                )
    return data, events, {"max_current_a": max_i_err, "max_area_a_s": max_area_err}


def fit(data, half_period, split, dense, channel, truth):
    if split:
        samples = data.reshape(-1, len(FIELDS))
        dt = half_period
    else:
        samples = data.mean(axis=1)
        samples[:, 0] = data[:, 0, 0]
        samples[:, 1] = data[:, 1, 1]
        samples[:, 3] = data[:, :, 3].sum(axis=1)
        dt = 2 * half_period
    i0, i1, i_mean, angle_delta = samples[:, :4].T
    mean = i_mean if dense else (i0 + i1) / 2
    matrix = np.stack((mean, (i1 - i0) / dt, angle_delta / dt), axis=1) * SCALES
    y = samples[:, channel]
    x = np.concatenate((matrix.real, matrix.imag), axis=0)
    target = np.concatenate((y.real, y.imag))
    z, _, rank, sing = np.linalg.lstsq(x, target, rcond=1e-12)
    est = z * SCALES
    error = 100 * (est / truth - 1)
    return {
        "fit": est.tolist(), "rank": int(rank),
        "condition": float(sing[0] / sing[-1]) if rank == len(SCALES) else None,
        "signed_error_percent": error.tolist(), "max_percent": float(max(abs(error))),
        "residual_v_rms": float(np.sqrt(np.mean((x @ z - target)**2))),
    }


def validate(output):
    output.mkdir(parents=True, exist_ok=True)
    result = {
        "backend": "motulator carrier / exact stationary SPMSM / scipy DOP853 audit",
        "matlab_fallback_reason": "not available on this runner",
        "base": BASE, "motulator": MOTULATOR, "python": platform.python_version(),
        "numpy": np.__version__, "scipy": scipy.__version__, "columns": FIELDS,
        "thresholds": {
            "mechanism_percent": MECHANISM_MAX_PERCENT,
            "trapezoid_percent": TRAPEZOID_MAX_PERCENT,
            "same_mean_v": 1e-8, "min_half_difference_v_rms": .05,
            "max_audit_current_a": 1e-9, "max_audit_area_a_s": 1e-12,
        },
        "raw_constants": {"warmup_s": WARMUP_S, "score_s": SCORE_S,
                          "shift_s": EDGES_S.tolist(), "added_path_ohm": PATH_OHM},
        "paper": "10.3390/s26031072", "cases": {}, "failures": [],
    }
    fails = result["failures"]
    for motor, amp in itertools.product(MOTORS, (0., .5)):
        original = None
        for arm, shifts, path in (
            ("clean", np.zeros(3), 0.), ("shift", EDGES_S, 0.),
            ("shift_with_drop", EDGES_S, PATH_OHM),
        ):
            case = f"{motor.name}_{amp}_{arm}"
            data, events, audit = simulate(motor, amp, shifts, path)
            if original is None:
                original = data[:, :, 5].copy()
            edge_difference = data[:, :, 5] - original
            full_difference = float(np.max(abs(edge_difference.mean(axis=1))))
            half_difference = float(np.sqrt(np.mean(abs(edge_difference)**2)))
            truth = np.array([motor.resistance, motor.inductance, motor.flux])
            fits = {}
            series = truth + np.array([path, 0, 0])
            for split, dense, ch in itertools.product((False, True), (False, True), (4, 5, 6)):
                key = f"{'half' if split else 'full'}_{'dense' if dense else 'trap'}_{FIELDS[ch]}"
                entry = fit(data, 1 / (2 * motor.pwm_hz), split, dense, ch, truth)
                entry["within_3_percent_of_motor"] = entry["max_percent"] <= TRAPEZOID_MAX_PERCENT
                fits[key] = entry
                if amp and dense and ch in (5, 6):
                    targets = series if ch == 5 else truth
                    err = max(abs(np.asarray(entry["fit"]) / targets - 1)) * 100
                    if entry["rank"] != 3 or err > MECHANISM_MAX_PERCENT:
                        fails.append([case, key, float(err)])
            if full_difference > 1e-8 or (amp and arm != "clean" and half_difference <= .05):
                fails.append([case, "timing", full_difference, half_difference])
            if audit["max_current_a"] > 1e-9 or audit["max_area_a_s"] > 1e-12:
                fails.append([case, "independent_integration", audit])
            raw = output / f"{case}.npz"
            np.savez_compressed(raw, aperture_data=data, gate_intervals=events)
            result["cases"][case] = {
                "motor": motor._asdict(), "amp_a_peak": amp, "series_ohm": path,
                "carriers": len(data), "full_edge_difference_v": full_difference,
                "half_edge_difference_v_rms": half_difference,
                "audit": audit, "fits": fits, "raw_file": raw.name,
            }
    result["passed"] = not fails
    (output / "summary.json").write_text(json.dumps(result, indent=2) + "\n")
    return result


def main():
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument("--output", type=Path, required=True)
    result = validate(args.parse_args().output)
    print(f"Cases: {len(result['cases'])}; failures: {result['failures']}")
    if not result["passed"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()

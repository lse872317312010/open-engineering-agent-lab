"""Conditional Hsu et al. observer/FFT timing benchmark (DOI 10.1109/ACCESS.2025.3609303)."""

from __future__ import annotations

import argparse
import json
import math
from dataclasses import dataclass
from pathlib import Path
from types import SimpleNamespace

import numpy as np

from benchmarks.reproduce_hu_fscd import advance_electrical
from oeal.models.pmsm import MotorParameters

DOI = "10.1109/ACCESS.2025.3609303"
SOURCE = "https://ieeexplore.ieee.org/stampPDF/getPDF.jsp?arnumber=11162538#page=1"
R, L, FLUX = 1.875, 0.00765, 0.0866
POLE_PAIRS = 4
PORTS = ("physical", "sensed", "observer")


def positive(value: float, name: str) -> float:
    if isinstance(value, bool) or not math.isfinite(value) or value <= 0:
        raise ValueError(f"{name} must be finite and positive")
    return value


@dataclass(frozen=True)
class Timing:
    pwm_hz: int
    sample_hz: int
    modulator_hz: float = 20e6
    decimation: int = 64

    def __post_init__(self):
        for value in (self.pwm_hz, self.sample_hz, self.decimation):
            if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
                raise ValueError("PWM, sample rate, decimation must be positive integers")
        if self.sample_hz != 2 * self.pwm_hz:
            raise ValueError("source fixture requires asymmetric 2x PWM updates")
        positive(self.modulator_hz, "modulator rate in Hz")
        if not 0 < self.feedback_delay_s < self.period_s:
            raise ValueError("feedback delay must be shorter than one control period; check Hz")

    @property
    def period_s(self):
        return 1 / self.sample_hz

    @property
    def feedback_delay_s(self):
        return 3 * self.decimation / (2 * self.modulator_hz)

    @property
    def assumed_delay_s(self):
        return 1.5 * self.period_s + self.feedback_delay_s


def estimate_delay(sensed, observed, sample_hz, frequencies_hz, max_abs_delay_s):
    """Principal-phase delay with an explicit independently known physical bound.

    Input records must be steady, coherent, simultaneous, and have the same timestamps.
    This routine rejects a declared noncoherent frequency, an ambiguous physical delay
    domain, a weak spectral line, or a result outside the declared bound. It cannot
    establish these assumptions from arbitrary data and does not unwrap phase blindly.
    """
    positive(sample_hz, "sample_hz")
    positive(max_abs_delay_s, "max_abs_delay_s")
    x, y = np.asarray(sensed, dtype=float), np.asarray(observed, dtype=float)
    f = np.asarray(frequencies_hz, dtype=float)
    if x.ndim != 1 or x.shape != y.shape or len(x) < 8:
        raise ValueError("sensed/observed need equal finite one-dimensional records")
    if not np.all(np.isfinite(x)) or not np.all(np.isfinite(y)):
        raise ValueError("nonfinite record")
    if f.ndim != 1 or not len(f) or not np.all(np.isfinite(f)):
        raise ValueError("invalid frequency list")
    if np.any(f <= 0) or np.any(f >= sample_hz / 2) or len(set(f)) != len(f):
        raise ValueError("frequencies must be distinct inside (0, Nyquist)")
    if 2 * max_abs_delay_s * max(f) >= 1:
        raise ValueError("phase alias: supplied delay domain reaches a half-cycle")
    real_bins = f * len(x) / sample_hz
    bins = np.rint(real_bins).astype(int)
    if not np.allclose(real_bins, bins, rtol=0, atol=1e-10):
        raise ValueError("noncoherent FFT frequency: choose exact bins")
    X, Y = np.fft.rfft(x), np.fft.rfft(y)
    if np.any(np.abs(X[bins]) < max(1e-12, 1e-9 * max(abs(X)))) or np.any(
        np.abs(Y[bins]) < max(1e-12, 1e-9 * max(abs(Y)))
    ):
        raise ValueError("weak or absent excitation line")
    d = np.angle(Y[bins] / X[bins]) / (2 * np.pi * f)
    if np.any(np.abs(d) > max_abs_delay_s * (1 + 1e-12)):
        raise ValueError("observed principal delay outside declared physical bound")
    # Independent direct DFT guards transform/sign/normalization.
    kernel = np.exp(-2j * np.pi * np.outer(bins, np.arange(len(x))) / len(x))
    direct_ref = max(np.max(abs(kernel @ x - X[bins])), np.max(abs(kernel @ y - Y[bins])))
    scale = max(1.0, float(max(abs(X))), float(max(abs(Y))))
    if direct_ref > 1e-10 * scale:
        raise ValueError("FFT and direct DFT disagree")
    return {
        "frequencies_hz": f.tolist(),
        "bin_indices": bins.tolist(),
        "delay_s": d.tolist(),
        "mean_delay_s": float(d.mean()),
        "spread_s": float(np.ptp(d)),
        "direct_dft_max_error": float(direct_ref),
    }


def tuned_gain(timing, estimate, inductance=L, *, max_spread_s):
    """Eq.45,49,50 candidate; no authority to infer a missing delay domain."""
    positive(inductance, "inductance")
    positive(max_spread_s, "max_spread_s")
    mean = estimate["mean_delay_s"]
    spread = estimate["spread_s"]
    if (
        not math.isfinite(mean)
        or not math.isfinite(spread)
        or not 0 < mean < timing.assumed_delay_s
        or not 0 <= spread <= max_spread_s
    ):
        raise ValueError("nonpositive, excessive, or inconsistent compensation")
    return inductance / (2 * (timing.assumed_delay_s - mean))


def bandwidths(frequencies_hz, response):
    """First downward crossing of phase -90 degrees and magnitude -3 dB separately."""
    f, h = np.asarray(frequencies_hz), np.asarray(response, dtype=complex)
    if (
        f.ndim != 1
        or f.shape != h.shape
        or len(f) < 2
        or not np.all(np.isfinite(f))
        or not np.all(np.isfinite(h))
        or np.any(f <= 0)
        or np.any(np.diff(f) <= 0)
        or np.any(abs(h) == 0)
    ):
        raise ValueError("invalid ordered frequency-response grid")
    phase = np.unwrap(np.angle(h)) * 180 / np.pi
    mag = 20 * np.log10(abs(h))
    result = {}
    for label, series, threshold in (
        ("phase_minus90_hz", phase, -90),
        ("magnitude_minus3db_hz", mag, -3),
    ):
        indices = np.flatnonzero((series[:-1] > threshold) & (series[1:] <= threshold))
        j = indices[0] if len(indices) else None
        result[label] = (
            None
            if j is None
            else float(np.interp(threshold, series[j : j + 2][::-1], f[j : j + 2][::-1]))
        )
    return result


def scalar_hold(x, u, dt):
    a = math.exp(-R * dt / L)
    return a * x + (1 - a) * u / R


def fixture(timing, mode, kp, *, observer_hz, inductance_scale=1.0, stale_voltage=False):
    """At standstill: exact scalar state space + actual OEAL numerical plant path."""
    if mode not in ("raw", "observer"):
        raise ValueError("unknown feedback port")
    positive(kp, "kp")
    positive(observer_hz, "observer_hz")
    positive(inductance_scale, "inductance_scale")
    if observer_hz >= timing.sample_hz / 2:
        raise ValueError("observer bandwidth exceeds Nyquist")
    T = timing.period_s
    a = math.exp(-R * T / (L * inductance_scale))
    g = (1 - a) / R
    q = math.exp(-2 * math.pi * observer_hz * T)
    kop, koi = a - q**2, (1 - q) ** 2
    ki = kp * R / L
    motor = MotorParameters(R, L, L, FLUX, POLE_PAIRS, 0.001)
    case = SimpleNamespace(w=0.0, h=T)

    def step(state, ref, use_native=False):
        x, oldx, u, oldu, hat, oi, pi = state
        sensed = scalar_hold(oldx, oldu, T - timing.feedback_delay_s)
        eo = sensed - hat
        oi += koi * eo
        pred = a * hat + g * (oldu if stale_voltage else u) + kop * eo + oi
        e = ref - (sensed if mode == "raw" else pred)
        pi += ki * T * e
        cmd = kp * e + pi
        nxt = (
            advance_electrical(case, motor, np.array([0.0, x]), 0, 0, u, 4)[1]
            if use_native
            else scalar_hold(x, u, T)
        )
        return np.array([nxt, x, cmd, u, pred, oi, pi]), np.array([x, sensed, pred, cmd])

    # Independent sampled linear reference obtained by exact-hold basis evaluation.
    basis = np.eye(7)
    A = np.column_stack([step(v, 0)[0] for v in basis])
    B = step(np.zeros(7), 1)[0]
    C = np.column_stack([step(v, 0)[1] for v in basis])
    D = step(np.zeros(7), 1)[1]
    rho = float(np.max(np.abs(np.linalg.eigvals(A))))
    return step, A, B, C, D, rho


def replay(
    timing, mode, kp, *, M, base_bin, observer_hz, inductance_scale=1.0, stale_voltage=False
):
    if (
        isinstance(M, bool)
        or not isinstance(M, int)
        or M < 16
        or isinstance(base_bin, bool)
        or not isinstance(base_bin, int)
        or not 0 < 4 * base_bin < M / 2
    ):
        raise ValueError("invalid coherent FFT domain")
    f = base_bin * np.arange(1, 5) * timing.sample_hz / M
    step, A, B, C, D, rho = fixture(
        timing,
        mode,
        kp,
        observer_hz=observer_hz,
        inductance_scale=inductance_scale,
        stale_voltage=stale_voltage,
    )
    result = {"feedback": mode, "kp": kp, "pole_radius": rho, "native_ticks": 0}
    if rho >= 1 - 1e-9:
        result["status"] = "withheld_unstable"
        return result
    state = np.zeros(7)
    samples = []
    max_error = 0.0
    max_u = 0.0
    for k in range(3 * M):
        # Deliberately small synthetic multitone; no inferred author amplitude.
        ref = 0.1 * float(np.sum(np.sin(2 * np.pi * f * k * timing.period_s)))
        nxt, outputs = step(state, ref, use_native=True)
        exact, _ = step(state, ref)
        max_error = max(max_error, float(np.max(np.abs(nxt - exact))))
        max_u = max(max_u, abs(outputs[3]))
        if k >= 2 * M:
            samples.append([ref, *outputs])
        state = nxt
    result.update(native_ticks=3 * M, native_exact_max=max_error, peak_command_v=max_u)
    if max_u > 300 / math.sqrt(3):
        result["status"] = "withheld_voltage_infeasible"
        return result
    traces = np.asarray(samples)
    try:
        delay = estimate_delay(
            traces[:, 2], traces[:, 3], timing.sample_hz, f, max_abs_delay_s=timing.assumed_delay_s
        )
    except ValueError as exc:
        result["delay_guard"] = str(exc)
    else:
        result["delay"] = delay

    def transfer(freq):
        z = np.exp(2j * np.pi * freq * timing.period_s)
        return C @ np.linalg.solve(z * np.eye(7) - A, B) + D

    bins = base_bin * np.arange(1, 5)
    spec = np.fft.rfft(traces, axis=0)
    measured = spec[bins, 1:] / spec[bins, :1]
    expected = np.array([transfer(freq) for freq in f])
    result["fft_reference_max"] = float(np.max(abs(measured - expected)))
    # Bounds are numerical fixture checks, not hardware acceptance criteria.
    if max_error > 1e-9 or result["fft_reference_max"] > 1e-6:
        result["status"] = "withheld_reference_disagreement"
        return result
    grid = np.geomspace(10, timing.sample_hz * 0.4995, 2600)
    h = np.array([transfer(freq) for freq in grid])
    result["ports"] = {name: bandwidths(grid, h[:, j]) for j, name in enumerate(PORTS)}
    result["status"] = "conditional_fixture_only"
    return result


def benchmark(pwm_hz):
    timing = Timing(pwm_hz, 2 * pwm_hz)
    M, b, fn = {10000: (256, 7, 5000), 30000: (1024, 9, 6000)}[pwm_hz]
    initial = L / (2 * timing.assumed_delay_s)
    config = dict(M=M, base_bin=b, observer_hz=fn)
    raw = replay(timing, "raw", initial, **config)
    obs = replay(timing, "observer", initial, **config)
    stale = replay(timing, "observer", initial, stale_voltage=True, **config)
    half = replay(timing, "observer", initial, inductance_scale=0.5, **config)
    # This tolerance and physical domain are synthetic fail-closed fixture choices,
    # not asserted to be the author's firmware acceptance thresholds.
    tolerance = timing.assumed_delay_s * 0.1
    try:
        if obs["status"] != "conditional_fixture_only":
            raise ValueError("observer evidence is not admissible even as a fixture")
        revised = tuned_gain(timing, obs["delay"], max_spread_s=tolerance)
    except (ValueError, KeyError) as exc:
        boost = {"status": "withheld_delay_guard", "reason": str(exc), "native_ticks": 0}
        half_boost = dict(boost)
    else:
        boost = replay(timing, "observer", revised, **config)
        half_boost = replay(timing, "observer", revised, inductance_scale=0.5, **config)
    return {
        "doi": DOI,
        "source": SOURCE,
        "source_pdf_bytes_verified": False,
        "evidence_scope": "zero-speed conditional averaged hold; no full paper acceptance",
        "pwm_hz": timing.pwm_hz,
        "sample_hz": timing.sample_hz,
        "feedback_delay_s": timing.feedback_delay_s,
        "assumed_delay_s": timing.assumed_delay_s,
        "fft_length": M,
        "coherent_base_hz": b * timing.sample_hz / M,
        "max_allowed_delay_spread_s": tolerance,
        "cases": {
            "raw": raw,
            "observer": obs,
            "retuned": boost,
            "stale_voltage": stale,
            "half_inductance": half,
            "retuned_half_inductance": half_boost,
        },
        "original_numeric_reproduction": False,
        "hardware_verified": False,
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pwm-hz", type=int, choices=(10000, 30000), default=10000)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args(argv)
    value = json.dumps(benchmark(args.pwm_hz), indent=2, allow_nan=False) + "\n"
    if args.output is None:
        print(value, end="")
    else:
        with args.output.open("x", encoding="utf-8") as dest:
            dest.write(value)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

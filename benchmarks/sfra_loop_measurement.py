"""Determine which closed-loop transfer was measured in a sampled simulation."""

import argparse
import cmath
import csv
import json
import math
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from oeal.current_control import CurrentPIParameters, CurrentPIState, current_control_step
from oeal.models.pmsm import MotorParameters, PMSMInput, PMSMState, state_derivative

TS = 50e-6
N = 1600
TONES = (250, 500, 1000, 2000, 2500, 4000, 6000, 8000)
AMPLITUDES = (0.05, 0.10)
BETAS = (1.0, 0.5)
KP, KI, BUS, FLUX, RS = 6.0, 2250.0, 48.0, 0.003, 0.3
CASES = (("zero", 0, 0.0008, 0),
         ("forward", 7000, 0.0008, 1),
         ("reverse_plus30pct_l", -7000, 0.00104, 1))
TRANSFER_TOL = 5e-7


def require(ok, message):
    if not ok:
        raise ValueError(message)


def rotation(c):
    return np.array([[c.real, -c.imag], [c.imag, c.real]])


def right(a, b):
    singular = np.linalg.svd(b, compute_uv=False)
    require(singular[-1] > 1e-12 and singular[0] <= 100 * singular[-1],
            "rank-deficient or ill-conditioned measurement matrix")
    return np.linalg.solve(b.T, a.T).T


def project(samples, indices, stamps, hz):
    require(np.array_equal(indices, stamps), "unaligned channel epochs")
    require(len(indices) == N and np.all(np.diff(indices) == 1), "non-contiguous sample epochs")
    require(abs(hz * TS * N - round(hz * TS * N)) < 1e-12, "noncoherent tone")
    require(np.isfinite(samples).all(), "nonfinite samples")
    phase = np.exp(2j * np.pi * hz * TS * indices)
    amp = (2 / N) * np.einsum("i,ij->j", phase.conj(), samples)
    residue = np.linalg.norm(samples - np.real(phase[:, None] * amp[None, :]))
    fit = residue / max(np.linalg.norm(samples), 1e-16)
    require(fit <= 1e-5, f"poor harmonic fit ({fit:.3g})")
    return amp, float(fit)


def scalar(k, hz, reference):
    s = y = 0.0
    data = []
    ticks = np.arange(N, 2 * N)
    for i in range(2 * N):
        v = math.cos(2 * math.pi * hz * TS * i)
        r, w = (v, 0.0) if reference else (0.0, v)
        u = 2.4 * (r + 0.24 * (k - 2.4) * s) - k * y
        x = u + w
        if i >= N:
            data.append((r, w, u, x, y))
        s = (0.82 - 0.24 * 2.4) * s + r
        y = 0.82 * y + 0.24 * x
    channels, _ = project(np.array(data), ticks, ticks, hz)
    return channels


def scalar_checks():
    ref_delta = return_error = 0.0
    data = []
    for k in (2.4, 4.0):
        gains = []
        skew = None
        for hz in TONES:
            z = cmath.exp(2j * math.pi * hz * TS)
            r, _, _, _, y = scalar(k, hz, True)
            _, w, u, x, d = scalar(k, hz, False)
            measured_l = -u / x
            return_error = max(return_error, abs(measured_l - k * 0.24 / (z - 0.82)))
            ref_delta = max(ref_delta, abs(y / r - 2.4 * 0.24 / (z - 0.82 + 2.4 * 0.24)))
            gains.append({"hz": hz, "tracking_mag": abs(y / r), "disturbance_mag": abs(d / w),
                          "return_mag": abs(measured_l), "return_phase_deg": math.degrees(
                              cmath.phase(measured_l)
                          )})
            if hz == 2500:
                ticks = np.arange(N, 2 * N)
                signal = np.real(u * np.exp(2j * np.pi * hz * TS * (ticks - 1)))[:, None]
                unchecked, _ = project(signal, ticks, ticks, hz)
                skew = math.degrees(cmath.phase(unchecked[0] / u))
                require(abs(skew + 45) < 1e-8, "one-sample skew witness")
        theta = math.acos((1 + 0.82**2 - (0.24 * k)**2) / (2 * 0.82))
        data.append({
            "feedback_gain": k,
            "unity_hz": theta / (2 * math.pi * TS),
            "phase_margin_deg": 180 + math.degrees(cmath.phase(k * 0.24 /
                                                               (cmath.exp(1j * theta) - 0.82))),
            "unchecked_stamp_lag_2500hz_deg": skew, "sweep": gains,
        })
    require(ref_delta < 1e-12 and return_error < 1e-12, "scalar analytic mismatch")
    return {"controllers": data, "shared_tracking_error": ref_delta,
            "return_ratio_error": return_error}


@dataclass(frozen=True)
class Plant:
    rpm: int
    inductance: float
    delay: int

    @property
    def omega(self):
        return self.rpm * 10 * 2 * math.pi / 60

    @property
    def coefficients(self):
        d = cmath.exp(-1j * self.omega * TS)
        return d * math.exp(-RS * TS / self.inductance), (
            d * -math.expm1(-RS * TS / self.inductance) / RS
        )

    def plant(self, z):
        a, b = self.coefficients
        return z**-self.delay * np.linalg.solve(z * np.eye(2) - rotation(a), rotation(b))


def numeric_interval(plant, y, u):
    motor = MotorParameters(RS, plant.inductance, plant.inductance, FLUX, 10, 0.002)

    def f(t, i):
        v = u * cmath.exp(-1j * plant.omega * t)
        s = PMSMState(i.real, i.imag, plant.omega / 10)
        d = state_derivative(s, PMSMInput(v.real, v.imag + plant.omega * FLUX), motor)
        return complex(d.id_a, d.iq_a)

    h = TS / 32
    for tick in range(32):
        t = tick * h
        k1 = f(t, y)
        k2 = f(t + h / 2, y + h / 2 * k1)
        k3 = f(t + h / 2, y + h / 2 * k2)
        k4 = f(t + h, y + h * k3)
        y += h / 6 * (k1 + 2 * k2 + 2 * k3 + k4)
    return y


def time_sweep(model, beta, hz, amp, axis, role):
    """Return steady records with all signals at the loop input's declared epoch."""
    w_rad = 2 * math.pi * hz * TS
    basis = 1 if axis == 0 else 1j
    available = BUS / math.sqrt(3) - abs(model.omega * FLUX)
    params = CurrentPIParameters(KP, KI, KP, KI, available, 8, 2000)
    pi = CurrentPIState()
    a, b = model.coefficients
    y = pending = 0j
    raw = []
    for k in range(2 * N):
        tone = amp * math.cos(w_rad * k) * basis
        r, w = (tone, 0j) if role == "reference" else (0j, tone)
        ff = ((beta - 1) * KP) * r
        c = current_control_step(
            params, pi, reference_d_a=r.real, reference_q_a=r.imag,
            measured_d_a=y.real, measured_q_a=y.imag, period_s=TS,
            feedforward_d_v=ff.real, feedforward_q_v=ff.imag,
        )
        u = complex(c.vd_v, c.vq_v)
        x = u + w
        require(not c.voltage_limited and not c.current_reference_limited and abs(x) <= available,
                "injection or controller violates linear headroom")
        applied = pending if model.delay else x
        if k >= N:
            raw.append([part for v in (r, w, u, x, y, applied) for part in (v.real, v.imag)])
        pi, pending, y = c.next_state, x, a * y + b * applied
    return np.asarray(raw)


def dq_tone(model, beta, hz, amp, raw_file=None):
    ticks = np.arange(N, 2 * N)
    fits = []
    roles = {}
    for role in ("reference", "actuator"):
        columns = []
        for axis in (0, 1):
            series = time_sweep(model, beta, hz, amp, axis, role)
            v, residual = project(series, ticks, ticks, hz)
            columns.append(v)
            fits.append(residual)
            if raw_file is not None:
                labels = ("r_d_a", "r_q_a", "w_d_v", "w_q_v", "u_d_v", "u_q_v",
                          "x_d_v", "x_q_v", "y_d_a", "y_q_a", "hold_d_v", "hold_q_v")
                name = raw_file / f"example-{role}-axis-{axis}.csv"
                with name.open("w", newline="", encoding="utf-8") as f:
                    write = csv.writer(f, lineterminator="\n")
                    write.writerow(("sample_tick", "u_tick", *labels))
                    write.writerows((k, k, *row) for k, row in zip(ticks, series, strict=True))
        roles[role] = np.array(columns).T
    actuator = roles["actuator"]
    w, u, x, y = (actuator[i:i+2] for i in (2, 4, 6, 8))
    reference = roles["reference"]
    results = {
        "plant": right(y, x), "return": -right(u, x),
        "sensitivity": right(x, w), "disturbance": right(y, w),
        "tracking": right(reference[8:10], reference[:2]),
    }
    return results, max(fits), float(np.linalg.cond(x))


def analytic(model, beta, hz):
    z = cmath.exp(2j * math.pi * hz * TS)
    p = model.plant(z)
    i = KI * TS / (1 - 1 / z)
    loop = (KP + i) * p
    s = np.linalg.solve(np.eye(2) + loop, np.eye(2))
    return {"plant": p, "return": loop, "sensitivity": s,
            "disturbance": p @ s, "tracking": (beta * KP + i) * p @ s}


def error(a, b):
    return max(float(np.max(np.abs(v - b[k]))) for k, v in a.items())


def json_matrices(data):
    return {k: np.stack((v.real, v.imag), axis=-1).tolist() for k, v in data.items()}


def run(path):
    path.mkdir(parents=True, exist_ok=True)
    summary = {"scalar": scalar_checks(), "spinning": {}, "limits": {
        "frequency_hz": TONES, "amplitudes": AMPLITUDES, "ts_s": TS,
        "voltage_v": BUS, "resistance_ohm": RS, "flux_wb": FLUX, "kp": KP, "ki": KI,
        "relative_fit": 1e-5, "max_condition": 100, "max_transfer_error": TRANSFER_TOL,
    }}
    for name, rpm, inductance, delay in CASES:
        model = Plant(rpm, inductance, delay)
        a, b = model.coefficients
        y, u = 0.24 - 0.5j, 0.11 - 0.06j
        independent = abs(numeric_interval(model, y, u) - (a * y + b * u))
        require(independent <= 1e-9, "independent RK4 mismatch")
        sections = {}
        for hz in TONES:
            grouped = []
            phase = {}
            for beta in BETAS:
                by_amp = []
                for amp in AMPLITUDES:
                    illustrative = name == "forward" and hz == 2500 and beta == 1 and amp == 0.05
                    v, fit, cond = dq_tone(model, beta, hz, amp, path if illustrative else None)
                    expected = analytic(model, beta, hz)
                    diff = error(v, expected)
                    require(diff <= TRANSFER_TOL, f"analytic transfer mismatch {name} {hz}")
                    by_amp.append(v)
                    phase[f"{beta}:{amp}"] = {"matrices_re_im": json_matrices(v),
                                              "max_fit": fit, "condition_x": cond,
                                              "max_analytic_error": diff}
                require(error(*by_amp) <= TRANSFER_TOL, "no linear amplitude plateau")
                grouped.append(by_amp[0])
            match = abs(grouped[0]["return"] - grouped[1]["return"]).max()
            require(match <= TRANSFER_TOL, "reference-only change altered measured return ratio")
            sections[str(hz)] = {"runs": phase, "beta_return_delta": float(match),
                                 "beta_tracking_q_mag": [float(abs(x["tracking"][1, 1]))
                                                         for x in grouped]}
        summary["spinning"][name] = {
            "rpm": rpm, "inductance_h": inductance, "delay_ticks": delay,
            "rk4_exact_error_a": independent, "tones": sections,
        }
    (path / "summary.json").write_text(json.dumps(summary, indent=2, allow_nan=False) + "\n",
                                       encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    run(parser.parse_args().output)


if __name__ == "__main__":
    main()

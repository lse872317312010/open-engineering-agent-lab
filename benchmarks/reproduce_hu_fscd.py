"""Reproduce Hu et al. (10.1109/TTE.2025.3619989), 1-DOF FSCD core, in OEAL."""

import argparse
import cmath
import csv
import json
import math
from collections import deque
from dataclasses import asdict, dataclass, replace
from numbers import Integral
from pathlib import Path

import numpy as np

from oeal.current_control import CurrentPIParameters, CurrentPIState, current_control_step
from oeal.foc import average_svpwm
from oeal.models import MotorParameters, PMSMInput, PMSMState, state_derivative
from oeal.multiphysics import rk4
from oeal.transforms import inverse_park, park

K = 0.4
TARGET_A = 0.25
START = 5
N_TICKS = 160
DOI = "10.1109/TTE.2025.3619989"
CHECKS = {"cross_axis": 1e-10, "integrator_a": 2e-6, "bandwidth_relative": 0.005}
TARGET_BUS_V = 48.0
TARGET_FLUX_WB = 0.003


@dataclass(frozen=True)
class Case:
    resistance: float
    inductance: float
    electrical_hz: float
    ts: float
    n: int
    m: int

    def __post_init__(self):
        if any(isinstance(x, bool) or not isinstance(x, Integral) for x in (self.n, self.m)):
            raise ValueError("Hu subperiod counts must be integers")
        if self.n < 1 or not 0 <= self.m <= self.n:
            raise ValueError("Hu subperiod counts require n >= 1 and 0 <= m <= n")

    @property
    def h(self) -> float:
        return self.ts / self.n

    @property
    def w(self) -> float:
        return 2 * math.pi * self.electrical_hz

    def substep(self) -> tuple[complex, complex, complex]:
        """SPMSM specialization of Eq. (5) for a stationary-frame voltage hold."""
        a = complex(-self.resistance / self.inductance, -self.w)
        g = cmath.exp(a * self.h)
        h = cmath.exp(-1j * self.w * self.h) * (
            -math.expm1(a.real * self.h) / -a.real
        )
        emf = (g - 1) / a
        return g, h, emf

    def matrices(self) -> tuple[complex, complex, complex]:
        """Apply Eq. (7) to angle-projected constant/dual dq commands."""
        g, h, _ = self.substep()
        terms = [g ** (self.n - i - 1) * h for i in range(self.n)]
        return g**self.n, sum(terms[self.m:]), sum(terms[:self.m])


def dq(value: complex):
    """A physical rotation/scale, before introducing complex Fourier frequency."""
    return np.array([[value.real, -value.imag], [value.imag, value.real]])


def paper_parts(case: Case, dual: bool):
    g, p1, p2 = case.matrices()
    if dual and case.m == case.n:
        # Eq. (2c) leaves no u1 slots. Eq. (16) only balances two active
        # outputs. Keep the delayed term of (11a) on the unused port and
        # apply (11b) with Phi1 = 0, y = 1 through the existing queue.
        b = p2.conjugate()
        return g, p1, p2, (0j, b, b, 0j)
    x, y = (1 + case.m / (case.n - case.m), 1) if dual else (1, 0)
    # The adjugate in (11) is conjugation for this SPMSM; use det(Phi1+Phi2)
    # from the DC gain identity to define the normalization unambiguously.
    a, b = p1.conjugate(), p2.conjugate()
    return g, p1, p2, (x * a, (1 - x) * a + b, a + y * b, (1 - y) * b)


def paper_normalizer(p1: complex, p2: complex) -> float:
    """Reject a singular or unrepresentable det(Phi1 + Phi2) before division."""
    magnitude = abs(p1 + p2)
    determinant = magnitude * magnitude
    if not math.isfinite(determinant) or determinant <= 0:
        raise ValueError("Hu normalization requires finite positive det(Phi1 + Phi2)")
    return determinant


def paper_loop(case: Case, frequencies, dual: bool):
    g, p1, p2, (a, b, c, d) = paper_parts(case, dual)
    z = np.exp(2j * math.pi * np.asarray(frequencies) * case.ts)[:, None, None]
    eye = np.eye(2)
    v = K * case.inductance / paper_normalizer(p1, p2) * (z * eye - dq(g)) / (z - 1)
    combined = dq(p1) @ (dq(a) + dq(b) / z) + dq(p2) @ (dq(c) + dq(d) / z) / z
    return np.linalg.solve(case.inductance * (z * eye - dq(g)), combined @ v)


def closed_paper(loop):
    return np.linalg.solve(np.eye(2) + loop, loop)


def closed_pi(case: Case, frequencies, tune_rad_s: float):
    g, p1, p2 = case.matrices()
    z = np.exp(2j * math.pi * np.asarray(frequencies) * case.ts)[:, None, None]
    eye = np.eye(2)
    plant = np.linalg.solve(
        case.inductance * (z * eye - dq(g)), dq(p1) + dq(p2) / z,
    )
    pi = tune_rad_s * (
        case.inductance + case.resistance * case.ts * z / (z - 1)
    ) * eye
    cross_feedforward = dq(1j * case.w * case.inductance)
    return np.linalg.solve(eye + plant @ (pi - cross_feedforward), plant @ pi)


def crossing(f, response, magnitude: float) -> tuple[float, float]:
    levels = np.abs(response)
    idx = int(np.flatnonzero((levels[:-1] >= magnitude) & (levels[1:] < magnitude))[0])
    weight = (magnitude - levels[idx]) / (levels[idx + 1] - levels[idx])
    phase = np.unwrap(np.angle(response))
    return (
        float(f[idx] + weight * (f[idx + 1] - f[idx])),
        float(math.degrees(phase[idx] + weight * (phase[idx + 1] - phase[idx]))),
    )


def match_pi(case, cutoff_hz: float) -> float:
    # Tune at only the nominal plant's first q-axis -3 dB point, before step tests.
    target = 1 / math.sqrt(2)
    lo, hi = 1.0, 2 * math.pi / case.ts
    for _ in range(45):
        middle = (lo + hi) / 2
        q = closed_pi(case, [cutoff_hz], middle)[0, 1, 1]
        if abs(q) < target:
            lo = middle
        else:
            hi = middle
    return (lo + hi) / 2


def advance_electrical(actual, motor, currents, t, applied_a, applied_b, subdivisions):
    """Fixed-speed electrical projection under one stationary alpha/beta hold."""
    def rhs(at, state, alpha=applied_a, beta=applied_b):
        vd, vq = park(alpha, beta, actual.w * at)
        x = PMSMState(*state, actual.w / motor.pole_pairs,
                      actual.w * at / motor.pole_pairs)
        dx = state_derivative(x, PMSMInput(vd, vq), motor)
        return np.array([dx.id_a, dx.iq_a])

    step = actual.h / subdivisions
    for part in range(subdivisions):
        currents = rk4(rhs, t + part * step, currents, step)
    return currents


def simulate(nominal, actual, mode, pi_tune, *, exact=False, subdivisions=8):
    """1-DOF, fixed speed, shared equilibrium and limits. Each command is applied once."""
    dual = mode in ("hu_dual", "dual_dq")
    if not dual and mode not in ("pi", "hu_single", "single_dq"):
        raise ValueError("unknown Hu simulation mode")
    if dual and nominal.m == nominal.n and actual.m != actual.n:
        raise ValueError("Hu full-delay design has no active first command")
    g, h, emf = actual.substep()
    ng, p1, p2, (a, b, c, d) = paper_parts(nominal, dual)
    normalizer = 1.0 if mode == "pi" else paper_normalizer(p1, p2)
    motor = MotorParameters(
        actual.resistance, actual.inductance, actual.inductance, TARGET_FLUX_WB, 10, 0.002,
    )
    feed = 1j * actual.w * motor.flux_linkage_wb
    equilibrium = feed * emf / h
    volts = TARGET_BUS_V / math.sqrt(3)
    if abs(equilibrium) >= volts:
        raise ValueError("equilibrium outside linear modulation")
    queue = deque([equilibrium] * actual.m)
    previous_error = v0 = 0j
    currents = np.zeros(2)
    pi_state = CurrentPIState()
    pi = CurrentPIParameters(
        nominal.inductance * pi_tune, nominal.resistance * pi_tune,
        nominal.inductance * pi_tune, nominal.resistance * pi_tune, volts, 10, pi_tune,
    )
    rows, limited = [], 0
    for k in range(N_TICKS):
        ref = 1j * (TARGET_A if k >= START else 0.0)
        i = complex(*currents)
        rows.append((k * actual.ts, *currents, ref.imag))
        if mode == "pi":
            f = equilibrium + 1j * nominal.w * nominal.inductance * i
            u = current_control_step(
                pi, pi_state, reference_d_a=ref.real, reference_q_a=ref.imag,
                measured_d_a=i.real, measured_q_a=i.imag, period_s=actual.ts,
                feedforward_d_v=f.real, feedforward_q_v=f.imag,
            )
            pi_state = u.next_state
            u1 = u2 = complex(u.vd_v, u.vq_v)
            limited += int(u.voltage_limited)
        else:
            e = ref - i
            new_v0 = v0 + K / normalizer * nominal.inductance * (e - ng * previous_error)
            u1 = None if actual.m == actual.n else equilibrium + a * new_v0 + b * v0
            u2 = equilibrium + c * new_v0 + d * v0
            v0, previous_error = new_v0, e
        queue.extend([u1] * (actual.n - actual.m) + [u2] * actual.m)
        for j in range(actual.n):
            sample = queue.popleft()
            t = k * actual.ts + j * actual.h
            alpha, beta = inverse_park(sample.real, sample.imag, actual.w * t)
            applied_a, applied_b, _ = average_svpwm(alpha, beta, TARGET_BUS_V)
            limited += int(abs(sample) > volts + 1e-12)
            if exact:
                vd, vq = park(applied_a, applied_b, actual.w * t)
                z = g * complex(*currents) + (h * complex(vd, vq) - emf * feed) / actual.inductance
                currents = np.array([z.real, z.imag])
            else:
                currents = advance_electrical(
                    actual, motor, currents, t, applied_a, applied_b, subdivisions,
                )
    return np.array(rows), limited


def frequency_grid(ts):
    return np.geomspace(0.1, 0.499 / ts, 4096)


def run(output: Path) -> dict:
    output.mkdir(parents=True, exist_ok=True)
    paper = Case(0.57, 0.00375, 500.0, 200e-6, 4, 2)
    f = frequency_grid(paper.ts)
    loops = {mode: paper_loop(paper, f, dual) for mode, dual in (("single_dq", False),
                                                               ("dual_dq", True))}
    freq_data = []
    for mode, loop in loops.items():
        fc, phase = crossing(f, loop[:, 1, 1], 1)
        max_cross = float(np.abs(loop[:, 0, 1]).max())
        freq_data.append({"mode": mode, "crossover_hz": fc, "phase_margin_deg": phase + 180,
                          "max_cross_axis_loop_gain": max_cross})
    np.savetxt(output / "paper_fig6_reconstruction.csv", np.column_stack((
        f, np.abs(loops["single_dq"][:, 1, 1]), np.angle(loops["single_dq"][:, 1, 1]),
        np.abs(loops["dual_dq"][:, 1, 1]), np.angle(loops["dual_dq"][:, 1, 1]),
    )), delimiter=",", header="frequency_hz,single_abs,single_phase_rad,dual_abs,dual_phase_rad")
    rows = []
    max_numeric = 0.0
    match_errors = []
    for hz in (125.0, 7000 * 10 / 60):
        nominal = Case(0.3, 0.0008, hz, 50e-6, 2, 1)
        f = frequency_grid(nominal.ts)
        q = closed_paper(paper_loop(nominal, f, True))[:, 1, 1]
        target_bw, _ = crossing(f, q, 1 / math.sqrt(2))
        tune = match_pi(nominal, target_bw)
        baseline_bw, _ = crossing(f, closed_pi(nominal, f, tune)[:, 1, 1], 1 / math.sqrt(2))
        match_errors.append(abs(baseline_bw / target_bw - 1))
        for scale in (0.7, 1.0, 1.3):
            actual = replace(nominal, inductance=nominal.inductance * scale)
            for mode in ("pi", "hu_dual"):
                trace, limited = simulate(nominal, actual, mode, tune)
                independent, exact_limited = simulate(nominal, actual, mode, tune, exact=True)
                difference = np.abs(trace[:, 1:3] - independent[:, 1:3])
                max_numeric = max(max_numeric, float(difference.max()))
                peak_d = float(np.abs(trace[START:, 1]).max())
                q_iae = float(np.sum(np.abs(trace[START+1:START+21, 2] - TARGET_A)) * actual.ts)
                rows.append({"electrical_hz": hz, "inductance_scale": scale, "controller": mode,
                             "nominal_q_bandwidth_hz": baseline_bw if mode == "pi" else target_bw,
                             "peak_d_a": peak_d, "q_iae_20_samples_a_s": q_iae,
                             "limited_events": max(limited, exact_limited)})
                file = output / f"step-{hz:.3f}hz-{scale:.1f}-{mode}.csv"
                np.savetxt(file, trace, delimiter=",", header="time_s,id_a,iq_a,iq_ref_a")
    with (output / "step_matrix.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    checks_passed = (
        max(row["max_cross_axis_loop_gain"] for row in freq_data) < CHECKS["cross_axis"]
        and max(match_errors) <= CHECKS["bandwidth_relative"]
        and max_numeric <= CHECKS["integrator_a"]
        and not any(r["limited_events"] for r in rows)
    )
    result = {"doi": DOI, "evidence_level": "model_simulated", "algorithm": "1-DOF FSCD",
              "paper_k": K, "paper_model": asdict(paper),
              "target_model": {"rs_ohm": 0.3, "l_h": 0.0008, "ts_s": 50e-6, "n": 2, "m": 1,
                               "vbus_v": TARGET_BUS_V, "flux_wb": TARGET_FLUX_WB,
                               "iq_step_a": TARGET_A},
              "fig6a_m2": freq_data, "max_exact_vs_rk4_current_a": max_numeric,
              "max_relative_q_bandwidth_mismatch": max(match_errors),
              "thresholds": CHECKS, "checks_passed": checks_passed, "step_cases": rows}
    (output / "summary.json").write_text(
        json.dumps(result, indent=2, allow_nan=False) + "\n", encoding="utf-8",
    )
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    result = run(parser.parse_args().output)
    print(json.dumps(result, indent=2, allow_nan=False))
    return 0 if result["checks_passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())

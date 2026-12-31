"""Uniform-clock posterior torque of the dimensionally corrected Euler FOBS."""

from __future__ import annotations

import argparse
import cmath
import csv
import json
import math
from dataclasses import dataclass
from pathlib import Path

H = 1e-4
J = 1e-4
WN = 376.0
ZETA = 0.707


@dataclass(frozen=True)
class Model:
    h: float = H
    inertia: float = J
    a: float = 0.998

    @property
    def b(self) -> float:
        return self.h / self.inertia


@dataclass(frozen=True)
class Design:
    poles: tuple[complex, complex, complex]
    sums: tuple[float, float, float]
    gain: tuple[float, float, float]


def design(model: Model) -> Design:
    pole = cmath.exp(complex(-ZETA, math.sqrt(1 - ZETA**2)) * WN * model.h)
    p0 = math.exp(-WN * model.h)
    s1 = p0 + 2 * pole.real
    s2 = abs(pole)**2 + 2 * p0 * pole.real
    s3 = p0 * abs(pole)**2
    k_theta = 1 - s3 / model.a
    k_omega = (2 + model.a - k_theta - s1) / model.h
    k_torque = (s3 - (1 - s1) - s2) / (model.h * model.b)
    return Design((complex(p0), pole, pole.conjugate()), (s1, s2, s3),
                  (k_theta, k_omega, k_torque))


@dataclass
class Fobs:
    model: Model
    design: Design
    angle: float = 0.0
    speed: float = 0.0
    load: float = 0.0

    def step(self, measured: float, previous_torque: float) -> tuple[float, float]:
        prediction = self.angle + self.model.h * self.speed
        error = measured - prediction
        k_theta, k_omega, k_torque = self.design.gain
        self.angle = prediction + k_theta * error
        self.speed = (self.model.a * self.speed + self.model.b * (previous_torque - self.load)
                      + k_omega * error)
        self.load += k_torque * error
        return self.load, error


@dataclass
class QOracle:
    model: Model
    design: Design
    prior_torque: float = 0.0
    y1: float = 0.0
    y2: float = 0.0
    d1: float = 0.0
    d2: float = 0.0
    d3: float = 0.0

    def step(self, measured: float, previous_torque: float) -> float:
        s1, s2, s3 = self.design.sums
        k_torque = self.design.gain[2]
        a = self.model.a
        inverse_term = (measured - self.y1) - a * (self.y1 - self.y2)
        output = (
            s1 * self.d1 - s2 * self.d2 + s3 * self.d3
            - k_torque * self.model.h * self.model.b * self.prior_torque
            + k_torque * inverse_term
        )
        self.d3, self.d2, self.d1 = self.d2, self.d1, output
        self.y2, self.y1 = self.y1, measured
        self.prior_torque = previous_torque
        return output


@dataclass
class Plant:
    model: Model
    angle: float = 0.0
    speed: float = 0.0

    def step(self, achieved_mean: float, actual_load: float) -> float:
        self.angle += self.model.h * self.speed
        self.speed = self.model.a * self.speed + self.model.b * (achieved_mean - actual_load)
        return self.angle


def matched_rows():
    model = Model()
    gains = design(model)
    motor = Plant(model)
    state, oracle, early = Fobs(model, gains), QOracle(model, gains), QOracle(model, gains)
    for k in range(1, 10_001):
        torque = 0.0 if k <= 10 else 0.11 if k < 400 else 0.08 + 0.04 * math.cos(0.021 * k)
        external = 0.04 if 125 <= k < 550 else 0.0
        actual = motor.step(torque, external)
        measured = actual + 0.00015 * math.sin(0.16 * k)
        value, innovation = state.step(measured, torque)
        q_match = oracle.step(measured, torque)
        early.prior_torque = torque  # Inject the precise off-by-one negative control.
        q_early = early.step(measured, torque)
        yield {
            "k": k, "time_s": k * model.h, "u_interval_nm": torque, "external_load_nm": external,
            "angle_rad": actual, "measurement_rad": measured, "innovation_rad": innovation,
            "state_nm": value, "q_same_epoch_nm": q_match, "q_early_nm": q_early,
        }


def saturation_rows():
    model = Model(a=1.0)
    gains = design(model)
    motor, twin = Plant(model), Plant(model)
    torque_end = 0.0
    wh = 2 * math.pi * 500 * model.h
    alpha = math.exp(-wh)
    interval_ratio = -math.expm1(-wh) / wh
    labels = ("request", "limited_request", "end_sample", "interval_mean", "biased_mean",
              "twin_request", "twin_interval_mean")
    observers = {label: Fobs(model, gains) for label in labels}
    for k in range(1, 3001):
        request = 0.0 if k <= 100 else 0.12
        limited_request = min(request, 0.08)
        achieved_mean = limited_request + (torque_end - limited_request) * interval_ratio
        torque_end = limited_request + (torque_end - limited_request) * alpha
        actual_angle = motor.step(achieved_mean, 0.0)
        twin_external = request - achieved_mean
        twin_angle = twin.step(request, twin_external)
        inputs = (request, limited_request, torque_end, achieved_mean, 1.1 * achieved_mean,
                  request, request)
        row = {
            "k": k, "time_s": k * model.h, "angle_rad": actual_angle, "twin_angle_rad": twin_angle,
            "true_load_nm": 0.0, "twin_true_load_nm": twin_external,
            "request_nm": request, "achieved_mean_nm": achieved_mean, "achieved_end_nm": torque_end,
        }
        for label, sensor_torque in zip(labels, inputs, strict=True):
            measurement = twin_angle if label.startswith("twin_") else actual_angle
            estimate, error = observers[label].step(measurement, sensor_torque)
            row[f"{label}_d_nm"] = estimate
            row[f"{label}_e_rad"] = error
        yield row


def difference(rows: list[dict], first: str, second: str) -> float:
    return max(abs(row[first] - row[second]) for row in rows)


def summarize(matched: list[dict], sat: list[dict]) -> dict:
    steady = sat[-100:]
    peak = difference(matched, "state_nm", "q_same_epoch_nm")
    early_peak = difference(matched, "state_nm", "q_early_nm")
    twin_angle = difference(sat, "angle_rad", "twin_angle_rad")
    twin_request = difference(sat, "request_d_nm", "twin_request_d_nm")
    angle_2_deg = 10 * 180 / math.pi
    fixture = {}
    for label in ("request", "limited_request", "end_sample", "interval_mean", "biased_mean",
                  "twin_interval_mean"):
        d, e = f"{label}_d_nm", f"{label}_e_rad"
        fixture[label] = {
            "peak_abs_estimate_nm": max(abs(row[d]) for row in sat),
            "steady_mean_nm": math.fsum(row[d] for row in steady) / len(steady),
            "peak_innovation_deg_elec_10pp": max(abs(row[e]) for row in sat) * angle_2_deg,
            "steady_max_abs_innovation_rad": max(abs(row[e]) for row in steady),
        }
    checks = {
        "same_data_q_form": peak <= 1e-8,
        "early_torque_rejected": early_peak > 0.0005,
        "command_false_steady_load": abs(fixture["request"]["steady_mean_nm"] - 0.04) <= 1e-7,
        "quiet_innovation_despite_bias": fixture["request"]["steady_max_abs_innovation_rad"] < 1e-8,
        "interval_mean_high_information": fixture["interval_mean"]["peak_abs_estimate_nm"] <= 1e-8,
        "interval_mean_zero_innovation": fixture["interval_mean"]["peak_innovation_deg_elec_10pp"]
        <= 1e-11 * angle_2_deg,
        "limited_request_transient_bias": fixture["limited_request"]["peak_abs_estimate_nm"] > 1e-6,
        "end_sample_transient_bias": fixture["end_sample"]["peak_abs_estimate_nm"] > 1e-6,
        "torque_model_bias_visible": abs(fixture["biased_mean"]["steady_mean_nm"] - 0.008) <= 1e-7,
        "equal_encoder_evidence": twin_angle <= 2e-12,
        "command_only_cannot_distinguish": twin_request <= 1e-8,
        "achieved_input_distinguishes_real_load":
        abs(fixture["twin_interval_mean"]["steady_mean_nm"] - 0.04) <= 1e-7,
    }
    model = Model()
    gains = design(model)
    return {
        "scope": "synthetic uniform Euler disturbance-output only",
        "matched_samples": len(matched), "saturation_samples": len(sat),
        "matched_fixture": {
            "h_s": model.h, "inertia_kg_m2": model.inertia, "a": model.a,
            "pole_re_im": [[pole.real, pole.imag] for pole in gains.poles],
            "gain": gains.gain, "peak_q_difference_nm": peak,
            "peak_early_difference_nm": early_peak,
        },
        "different_physics_same_encoder": {
            "max_angle_separation_rad": twin_angle,
            "max_command_estimate_separation_nm": twin_request,
        },
        "saturation": fixture, "checks": checks, "passed": all(checks.values()),
    }


def run(output: Path) -> dict:
    matched, saturated = list(matched_rows()), list(saturation_rows())
    output.mkdir(parents=True, exist_ok=False)
    for name, rows in (("matched", matched), ("saturation", saturated)):
        with (output / f"{name}.csv").open("w", newline="", encoding="utf-8") as file:
            writer = csv.DictWriter(file, fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)
    result = summarize(matched, saturated)
    (output / "summary.json").write_text(json.dumps(result, indent=2, sort_keys=True) + "\n",
                                         encoding="utf-8")
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    result = run(parser.parse_args().output)
    print(json.dumps(result, indent=2, sort_keys=True))
    raise SystemExit(0 if result["passed"] else 1)

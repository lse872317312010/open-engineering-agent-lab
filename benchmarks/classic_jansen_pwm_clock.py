"""Jansen 1995 Fig12 exact source clocks, conditional switched salient RL."""

import argparse
import hashlib
import json
import math
from pathlib import Path

import numpy as np

from oeal.foc import average_svpwm
from oeal.multiphysics import rk4
from oeal.transforms import clarke

SHA = "a65b45673db477028f89ed7462e42df3d7ab91af99f7b11b8cab1fab580f0c34"
FS, FC, FPWM = 16000, 500, 3400
R, L, BUS, V = 0.47, 0.0045, 100.0, 4.0
T = 0.24
ANGLE = 0.37


def run_case(saliency, phase, switched, command_midpoint):
    # Synthetic fixed rotor differential inductance around source premod nominal.
    c, s = math.cos(ANGLE), math.sin(ANGLE)
    Q = np.array([[c, -s], [s, c]])
    ldq = np.array([L * (1 + saliency), L * (1 - saliency)])
    mat = Q @ np.diag(ldq) @ Q.T
    inv = np.linalg.inv(mat)
    omega = math.tau * FC
    phasor = np.linalg.solve(R * np.eye(2) + 1j * omega * mat, V * np.array([1, -1j]))
    exact_negative = (phasor[0].conjugate() + 1j * phasor[1].conjugate()) / 2
    pwm = 1 / FPWM
    segments = []
    for k in range(-1, math.ceil(T * FPWM) + 1):
        start = (k + phase) * pwm
        end = start + pwm
        if end <= 0 or start >= T:
            continue
        stamp = start + (pwm / 2 if command_midpoint else 0)
        a, b, duties = average_svpwm(V * math.cos(omega * stamp), V * math.sin(omega * stamp), BUS)
        if switched:
            left = (1 - np.array(duties)) / 2
            right = 1 - left
            cuts = sorted({0.0, 1.0, *left, *right})
            for u, v in zip(cuts[:-1], cuts[1:], strict=True):
                center = (u + v) / 2
                volts = BUS * ((center >= left) & (center < right))
                ab = np.array(clarke(*volts)[:2])
                segments.append((max(0.0, start + pwm * u), min(T, start + pwm * v), ab))
        else:
            segments.append((max(0.0, start), min(T, end), np.array([a, b])))
    segments = [x for x in segments if x[1] > x[0]]
    x = np.zeros(2)
    ref = x.copy()
    cur = 0.0
    index = 0
    samples = []
    err = 0.0
    steps = 0
    for n in range(1, round(T * FS) + 1):
        target = n / FS
        while target - cur > 1e-14:
            _, stop, u = segments[index]
            span = min(target, stop) - cur
            if span <= 1e-14:
                index += 1
                continue
            # Independent dq exact solution with physical held voltage, no native transform.
            ueq = Q.T @ u / R
            ref = Q @ (ueq + (Q.T @ ref - ueq) * np.exp(-R * span / ldq))
            subdivisions = math.ceil(span / 2e-5)
            dt = span / subdivisions
            for _ in range(subdivisions):
                x = rk4(lambda _, x, u=u: inv @ (u - R * x), cur, x, dt)
                cur += dt
                steps += 1
            err = max(err, float(np.max(abs(x - ref))))
        cur = target
        samples.append(x.copy())
    a = np.array(samples)[640:]
    time = np.arange(641, 3841) / FS
    signal = a[:, 0] + 1j * a[:, 1]
    shifted = signal * np.exp(1j * omega * time)
    coeff = np.mean(shifted)
    blocks = shifted.reshape(-1, 32).mean(axis=1)
    aliased = shifted.reshape(-1, 32)[:, -1]

    def phase_err(z):
        return np.angle(z / exact_negative) / 2 * 180 / math.pi

    return dict(
        saliency=saliency,
        pwm_phase_periods=phase,
        switched=switched,
        midpoint=command_midpoint,
        native_steps=steps,
        observer_samples=len(a),
        coherent_negative_A=abs(coeff),
        continuous_negative_A=abs(exact_negative),
        angle_error_deg=float(phase_err(coeff)) if saliency else None,
        window_max_angle_error_deg=float(np.max(abs(phase_err(blocks)))) if saliency else None,
        window_negative_min_A=float(np.min(abs(blocks))),
        window_negative_max_A=float(np.max(abs(blocks))),
        invalid_direct_IFO_decimated_A=float(abs(np.mean(aliased))),
        max_native_exact_error_A=err,
    )


def run(pdf):
    if hashlib.sha256(Path(pdf).read_bytes()).hexdigest() != SHA:
        raise ValueError("wrong PDF")
    cases = [
        (0.05, 0.0, False, True),
        (0.05, 0.0, True, True),
        (0.05, 0.5, True, True),
        (0.05, 0.0, True, False),
        (0.05, 0.5, True, False),
        (0.0, 0.0, True, True),
    ]
    return dict(
        source_sha256=SHA,
        doi="10.1109/28.370269",
        source="Fig12/13 source clocks",
        source_clocks_hz=dict(injection=FC, observer=FS, pwm=FPWM, IFO=500),
        conditional=dict(R_ohm=R, mean_L_H=L, bus_V=BUS, injection_V=V, rotor_rad=ANGLE),
        rows=[run_case(*case) for case in cases],
        original_scientific_acceptance=False,
        hardware_acceptance=False,
    )


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--source-pdf", required=True)
    p.add_argument("--out", required=True)
    a = p.parse_args()
    Path(a.out).write_text(
        json.dumps(run(a.source_pdf), indent=2, sort_keys=True, allow_nan=False) + "\n"
    )


if __name__ == "__main__":
    main()

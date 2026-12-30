"""De Luca 2006 p1627 scalar passivity condition: literal versus storage derivative."""

import argparse
import hashlib
import json
from pathlib import Path

import numpy as np

from oeal.multiphysics import rk4

SHA = "af39f2424cf90ab87cebc397d0f8c6c6954b5feb2f98eac0bb3d4f08b3f424db"
B, BS, M, KP = 0.04, 0.02, 0.2, 20.0
DT, N = 1e-5, 5000


def run_case(k, d, ds, dt):
    from scipy.linalg import expm

    # Coordinates v=theta_dot, z=theta_dot-q_dot. P is dissipation quadratic.
    matrix = np.array([[dt, (ds - d) / 2], [(ds - d) / 2, d]])
    eig, vec = np.linalg.eigh(matrix)
    v, z = 0.1 * vec[:, 0]
    x = np.array(
        [0.0, 0.0, v, v - z, 0.0]
    )  # theta, q, theta_dot, q_dot, energy dissipation integral

    def rhs(_, x):
        th, q, v, w, _ = x
        z = v - w
        spring = k * (th - q)
        u = -KP * th - dt * v
        torque = B / BS * u + (1 - B / BS) * spring + (d - B / BS * ds) * z
        a = (torque - spring - d * z) / B
        b = (spring + d * z) / M
        diss = dt * v * v + (ds - d) * v * z + d * z * z
        return np.array([v, w, a, b, diss])

    def energy(x):
        th, q, v, w, _ = x
        return 0.5 * (BS * v * v + M * w * w + k * (th - q) ** 2 + KP * th * th)

    # Independent shaped linear plant from Eq20 and substitution result after Eq23.
    A = np.array(
        [
            [0.0, 0.0, 1.0, 0.0],
            [0.0, 0.0, 0.0, 1.0],
            [-(KP + k) / BS, k / BS, -(dt + ds) / BS, ds / BS],
            [k / M, -k / M, d / M, -d / M],
        ]
    )
    transition = expm(A * DT)
    ref = x[:4].copy()
    initial = energy(x)
    peak = initial
    residual = 0.0
    max_state = np.zeros(4)
    initial_rate = -float(np.array([v, z]) @ matrix @ np.array([v, z]))
    max_torque = 0.0
    max_substitution = 0.0
    positive_steps = 0
    for i in range(N):
        th, q, v, w, _ = x
        spring = k * (th - q)
        torque = B / BS * (-KP * th - dt * v) + (1 - B / BS) * spring + (d - B / BS * ds) * (v - w)
        max_torque = max(max_torque, abs(torque))
        max_substitution = max(max_substitution, float(np.max(abs(rhs(0, x)[:4] - A @ x[:4]))))
        if rhs(0, x)[4] < 0:
            positive_steps += 1
        x = np.asarray(rk4(rhs, i * DT, x, DT))
        ref = transition @ ref
        max_state = np.maximum(max_state, abs(x[:4] - ref))
        peak = max(peak, energy(x))
        residual = max(residual, abs(energy(x) - initial + x[4]))
    return dict(
        K=k,
        D=d,
        Ds=ds,
        Dtheta=dt,
        printed_numeric_pass=d >= ((ds - d) ** 2 * dt / 4),
        storage_psd=bool(eig[0] >= -1e-14),
        minimum_dissipation_eigenvalue=float(eig[0]),
        initial_energy_J=initial,
        initial_energy_rate_W=initial_rate,
        peak_energy_J=peak,
        peak_energy_increase_J=peak - initial,
        final_energy_J=energy(x),
        positive_energy_rate_steps=positive_steps,
        max_energy_balance_J=residual,
        max_eq23_substitution_error=max_substitution,
        max_native_reference_error=max_state.tolist(),
        max_motor_torque_Nm=max_torque,
        native_steps=N,
    )


def run(pdf):
    if hashlib.sha256(Path(pdf).read_bytes()).hexdigest() != SHA:
        raise ValueError("wrong PDF")
    rows = [
        run_case(k, d, ds, dt)
        for k in (10000.0, 15000.0)
        for d, ds, dt in ((0.1, 1.0, 0.1), (0.1, 1.0, 10.0), (0.1, 0.1, 0.1))
    ]
    return dict(
        source_sha256=SHA,
        source="De Luca 2006 p1627 Eq20-25 and printed passivity condition",
        source_K_range_Nm_per_rad=[10000, 15000],
        source_printed_condition="D >= (Ds-D)^T Dtheta (Ds-D)/4",
        scalar_storage_condition="D >= (Ds-D)^2 / (4 Dtheta)",
        assumed=dict(B=B, Btheta=BS, M=M, Ktheta=KP, initial_velocity_coordinate_norm=0.1, dt_s=DT),
        rows=rows,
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

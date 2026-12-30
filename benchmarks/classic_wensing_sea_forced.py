"""Exact Wensing Eq14–20 forced SEA port witness; not a leg/hardware replay."""

import argparse
import hashlib
import json
import math
import os
import tempfile
from pathlib import Path

import numpy as np

from benchmarks.classic_paper_components import load, wensing_features, wensing_frequencies
from oeal.multiphysics import rk4

ROOT = Path(__file__).resolve().parents[1]
DOI = "10.1109/TRO.2016.2640183"
PDF_SHA = "839c9d00d293c638494e612e9e4e88d4c704a636a171a0804f59be575ebdf3f4"
COMPONENT_SHA = "a5cd8b637eccf37aba84153a74f0935a707f84413219dcc3807fe430ae2199aa"
COMPILER_SHA = "4b626f9d96cc4f3763f6da2e11defc82e1c9fd8143d8a8885c1410b8c85d5984"
SPEC_SHA = "1b061ec36bddd9466c3b07f4a06e56d83b8d03afd90427dce3ef4fbd118cf160"
TRANSCRIPT_SHA = "b735dfff64c112323e7531914f79ee33a5abaa0d78c14e62117494ee63d2e041"
PINS = {
    "src/oeal/multiphysics.py": "093bd7a0374a262343661903f5908a4833d64a8906ba0d7c24ae35df684cbcae",
    "benchmarks/classic_paper_components.py": COMPONENT_SHA,
    "src/oeal/algorithm_model.py": COMPILER_SHA,
    "examples/paper/classic_wensing.json": SPEC_SHA,
    "examples/paper/classic_wensing.md": TRANSCRIPT_SHA,
}
MB, ML, INERTIA, R, KI = 32.0, 3.0, 0.01, 0.1, 1e6


def digest(path):
    p = Path(path).absolute()
    if p.resolve() != p or not p.is_file():
        raise ValueError("exact unlinked file required")
    return hashlib.sha256(p.read_bytes()).hexdigest()


def matrices(ks):
    if not math.isfinite(ks) or ks <= 0:
        raise ValueError("positive series stiffness required")
    # Source q=[yb,theta,theta_m], y_l=yb+r*theta. Incremental about static loading.
    h = np.array([[MB + ML, R * ML, 0], [R * ML, R * R * ML, 0], [0, 0, INERTIA]])
    j = np.array([1.0, R, 0.0])
    a = np.array([0.0, -1.0, 1.0])
    k = KI * np.outer(j, j) + ks * np.outer(a, a)
    s = np.array([0.0, 0.0, 1.0])
    z = np.array([-R, 1.0, 1.0])
    return h, k, j, s, z


def source_coefficients(ks):
    alpha = INERTIA * R**2 * MB * ML
    beta = ks * (INERTIA * MB + INERTIA * ML + R**2 * MB * ML) + INERTIA * R**2 * KI * MB
    gamma = ks * KI * (MB * R**2 + INERTIA)
    num = ks * R * KI * MB
    high = (beta + math.sqrt(beta * beta - 4 * alpha * gamma)) / (2 * alpha)
    low = gamma / (alpha * high)
    return num, alpha, beta, gamma, math.sqrt(low), math.sqrt(high)


def source_force(t, coeff, command, sign=1):
    num, alpha, _, _, w1, w2 = coeff
    c = num / (alpha * (w2 * w2 - w1 * w1))
    if command == "step":
        a = (1 - math.cos(w1 * t)) / w1**2
        b = (1 - math.cos(w2 * t)) / w2**2
    elif command == "sine":
        nu = w1 / 2
        a = (math.sin(nu * t) - nu / w1 * math.sin(w1 * t)) / (w1 * w1 - nu * nu)
        b = (math.sin(nu * t) - nu / w2 * math.sin(w2 * t)) / (w2 * w2 - nu * nu)
    else:
        raise ValueError("unknown declared command")
    return sign * c * (a - b)


def forced(ks, command, scale, port="motor", sign=1):
    h, k, j, s, z = matrices(ks)
    coeff = source_coefficients(ks)
    w1, w2 = coeff[-2:]
    if port == "spring_output_wrong":
        s = np.array([0.0, 1.0, 0.0])
    elif port != "motor":
        raise ValueError("unknown actuator port")
    inv = np.linalg.inv(h)
    # 2 low-mode periods; grid resolved to >=80 samples/high-mode period.
    duration = 2 * math.tau / w1
    n = math.ceil(duration * w2 / math.tau * 80) * scale
    dt = duration / n

    def u(t):
        return sign * (1.0 if command == "step" else math.sin(w1 * t / 2))

    def f(t, x):
        q, v = x[:3], x[3:6]
        tau = u(t)
        return np.concatenate((v, inv @ (s * tau - k @ q), [tau * float(s @ v)]))

    x = np.zeros(7)
    max_error = energy_error = momentum_error = peak = 0.0
    max_work = 0.0
    max_zero = 0.0
    samples = []
    # Exact port rotational generalized force enters source H/K with no artificial damping.
    for i in range(n):
        t = i * dt
        x = rk4(f, t, x, dt)
        t = (i + 1) * dt
        q, v = x[:3], x[3:6]
        force = KI * float(j @ q)
        expected = source_force(t, coeff, command, sign)
        max_error = max(max_error, abs(force - expected))
        peak = max(peak, abs(force))
        energy = 0.5 * float(v @ h @ v + q @ k @ q)
        energy_error = max(energy_error, abs(energy - x[6]))
        max_work = max(max_work, abs(float(x[6])))
        pz = float(z @ h @ v)
        expected_pz = sign * (t if command == "step" else (1 - math.cos(w1 * t / 2)) / (w1 / 2))
        momentum_error = max(momentum_error, abs(pz - expected_pz))
        max_zero = max(max_zero, abs(float(z @ h @ q / (z @ h @ z))))
        if i + 1 in {round(n * fraction) for fraction in (0.05, 0.25, 0.5, 0.75, 1.0)}:
            samples.append(dict(time_s=t, force_N=force, source_eq16_N=expected))
    return dict(
        port=port,
        command=command,
        torque_amplitude_Nm=sign,
        steps=n,
        dt_s=dt,
        duration_s=duration,
        peak_abs_force_N=peak,
        independent_eq16_max_error_N=max_error,
        energy_balance_max_error_J=energy_error,
        max_abs_input_work_J=max_work,
        zero_mode_momentum_error_Nm_s=momentum_error,
        max_zero_mode_coordinate_rad=max_zero,
        samples=samples,
    )


def run(pdf):
    if digest(pdf) != PDF_SHA or Path(pdf).stat().st_size != 4871537:
        raise ValueError("exact Wensing source author proof required")
    for rel, sha in PINS.items():
        if digest(ROOT / rel) != sha:
            raise ValueError("reviewed native/compiler pin differs")
    model = load("wensing")
    rows = []
    for ks in (10.0, 70.0, 1000.0, 100000.0):
        h, k, j, s, z = matrices(ks)
        num, alpha, beta, gamma, w1, w2 = source_coefficients(ks)
        modes = wensing_frequencies(
            model.step(wensing_features(MB, ML, INERTIA, R, KI, ks), {})["outputs"]
        )
        eig = np.linalg.eigvalsh(
            np.linalg.solve(np.linalg.cholesky(h), k) @ np.linalg.inv(np.linalg.cholesky(h).T)
        )
        freq = [math.sqrt(max(0.0, float(e))) / math.tau for e in eig[1:]]
        err = max(abs(a - b) for a, b in zip(modes, freq, strict=True))
        if err > 1e-6:
            raise ValueError("independent mode check failed")
        runs = []
        for command in ("step", "sine"):
            for scale in (1, 2):
                runs.append(forced(ks, command, scale))
        # Source Eq6/7 rigid analytical step, at 1/4 low SEA period.
        me = ML + MB * INERTIA / (MB * R * R + INERTIA)
        wr = math.sqrt(KI / me)
        dc = num / gamma
        t = math.tau / w1 / 4
        sea = source_force(t, (num, alpha, beta, gamma, w1, w2), "step")
        rigid = dc * (1 - math.cos(wr * t))
        rows.append(
            dict(
                ks_Nm_rad=ks,
                source_eq16_frequency_Hz=[w1 / math.tau, w2 / math.tau],
                compiled_frequency_Hz=list(modes),
                independent_mass_matrix_frequency_Hz=freq,
                independent_modal_error_Hz=err,
                zero_mode_Kz_norm=float(np.linalg.norm(k @ z)),
                zero_mode_Jz=float(j @ z),
                zero_mode_input_projection=float(z @ s),
                dc_force_per_torque_N_per_Nm=dc,
                rigid_quarter_SEA_period_s=t,
                sea_force_at_quarter_period_N=sea,
                rigid_force_at_quarter_period_N=rigid,
                runs=runs,
            )
        )
    negative = forced(70.0, "step", 2, port="spring_output_wrong")
    opposite = forced(70.0, "step", 2, sign=-1)
    rigid_hz = math.sqrt(KI / (ML + MB * INERTIA / (MB * R * R + INERTIA))) / math.tau
    return dict(
        doi=DOI,
        source_pdf_sha256=PDF_SHA,
        benchmark_sha256=digest(__file__),
        code_pins=PINS,
        source_fig4_parameters=dict(mb_kg=MB, ml_kg=ML, I_kg_m2=INERTIA, r_m=R, ki_N_m=KI),
        source_printed_rigid_frequency_Hz=79.7,
        computed_rigid_frequency_Hz=rigid_hz,
        source_printed_ks70_low_Hz=13.5,
        source_printed_9Hz_lqr_not_reproduced=True,
        source_experimental_step_not_reproduced=True,
        source_fig4_is_model_not_measurement=True,
        source_input_torque_waveform_unknown=True,
        source_actual_clock_unknown=True,
        source_modeled_attached_spring=True,
        gravity_equilibrium_subtracted=True,
        rows=rows,
        wrong_spring_output_port=negative,
        negative_motor_torque=opposite,
        scientific_acceptance=False,
        hardware_acceptance=False,
    )


def write_fresh(path, result):
    p = Path(path).absolute()
    if p.exists() or p.is_symlink() or p.parent.resolve() != p.parent:
        raise ValueError("fresh unlinked output required")
    f = None
    try:
        with tempfile.NamedTemporaryFile(dir=p.parent, delete=False) as h:
            f = Path(h.name)
            h.write((json.dumps(result, sort_keys=True, indent=2, allow_nan=False) + "\n").encode())
            h.flush()
            os.fsync(h.fileno())
        os.link(f, p)
    finally:
        if f is not None:
            f.unlink()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pdf", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    if Path(args.output).exists() or Path(args.output).is_symlink():
        raise ValueError("fresh output required")
    write_fresh(args.output, run(args.pdf))


if __name__ == "__main__":
    main()

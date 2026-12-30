"""Qu et al. 2026 dual position feedback: source-framed mechanical experiment."""

import argparse
import hashlib
import json
import math
import subprocess
from dataclasses import replace
from pathlib import Path

import numpy as np

from benchmarks.track_e.joint import ideal_joint
from oeal.multiphysics import joint_rhs, joint_terms, rk4

DOI = "10.3390/s26041244"
PDF_SHA = "439fe7f6db8f83e51c4bb6d3ff079aa3869cf488d58a46b757bfddc7097299d7"
PDF_URL = (
    "https://mdpi-res.com/d_attachment/sensors/sensors-26-01244/article_deploy/sensors-26-01244.pdf"
)
JM, JL, KS, N, KT = 7.17e-5, 7.31, 50000.0, 81.0, 1.6
KP, KVP, KVI, T, DT = 32.0, 20.0, 80.0, 0.1, 1 / 16000
SOURCE_PEAKS = {"semi": (10.9215, -17.1958), "full": (13.5442, 11.9881)}
# Source Eq1 gives a one-side model, but Table 1 includes N. We test distinct
# consistent coordinate conventions, don't assume source gain scaling.
BRANCHES = (
    ("motor_coordinate_torque", N, 1.0, 1.0),
    ("motor_coordinate_current", N, 1.0, KT),
    ("output_coordinate_torque", N, 1 / N, 1.0),
    ("output_coordinate_current", N, 1 / N, KT),
    ("literal_unreflected_eq1", 1.0, 1.0, 1.0),
)


def source_guard(pdf):
    path = Path(pdf)
    if path.is_symlink() or not path.is_file() or path.stat().st_size != 4178929:
        raise ValueError("wrong original Qu PDF")
    if hashlib.sha256(path.read_bytes()).hexdigest() != PDF_SHA:
        raise ValueError("wrong original Qu PDF")
    txt = subprocess.run(
        ["pdftotext", "-f", "10", "-l", "10", "-layout", str(path), "-"],
        capture_output=True,
        check=True,
        text=True,
    ).stdout
    if not all(v in txt for v in ("7.17", "7.31", "50,000", "74.7699", "32, 20, 80", "1/16,000")):
        raise ValueError("Table1 visible source identity differs")


def models(ratio, scale, gain, mode):
    m, j = ideal_joint(JM, JL, KS)
    j = replace(j, ratio=ratio)
    size = 6 if mode == "blend" else 5
    if mode not in ("semi", "full", "blend"):
        raise ValueError("unknown feedback mode")

    def native(x, disturbance):
        feedback = scale * (
            x[0] if mode == "semi" else ratio * x[2] if mode == "full" else x[0] + x[5]
        )
        speed_error = -KP * feedback - scale * x[1]
        torque = gain * (KVP * speed_error + x[4]) + disturbance
        out = [*joint_rhs(x[:4], m, j, torque, 0.0), KVI * speed_error]
        if mode == "blend":
            out.append((ratio * x[2] - x[0] - x[5]) / T)
        return np.array(out)

    # Independent explicit state matrix in raw rotor and physical load coordinates.
    # θm/N−θl = shaft deflection; reflected reaction torque Ts/N.
    A = np.zeros((size, size))
    A[0, 1] = A[2, 3] = 1.0
    A[1, 0] = -KS / (JM * ratio**2)
    A[1, 2] = KS / (JM * ratio)
    A[3, 0] = KS / (JL * ratio)
    A[3, 2] = -KS / JL
    error = np.zeros(size)
    error[1] = -scale
    if mode == "semi":
        error[0] = -KP * scale
    elif mode == "full":
        error[2] = -KP * scale * ratio
    else:
        error[0] = error[5] = -KP * scale
        A[5, [0, 2, 5]] = [-1 / T, ratio / T, -1 / T]
    A[1] += gain * KVP / JM * error
    A[1, 4] += gain / JM
    A[4] = KVI * error
    B = np.zeros(size)
    B[1] = 1 / JM
    native_A = np.column_stack([native(e, 0.0) for e in np.eye(size)])
    native_B = native(np.zeros(size), 1.0)
    discrepancy = max(np.max(np.abs(native_A - A)), np.max(np.abs(native_B - B)))
    return native, A, B, float(discrepancy)


def frf(A, B, output_scale):
    from scipy.optimize import minimize_scalar

    eye = np.eye(len(B))

    def mag(f):
        return abs(np.linalg.solve(2j * math.pi * f * eye - A, B)[3]) * output_scale

    fs = np.geomspace(0.1, 1e3, 1800)
    vals = np.array([mag(f) for f in fs])
    i = int(np.argmax(vals))
    f = float(
        minimize_scalar(
            lambda z: -mag(z),
            bounds=(fs[max(i - 1, 0)], fs[min(i + 1, len(fs) - 1)]),
            method="bounded",
        ).x
    )
    return f, float(20 * math.log10(mag(f)))


def time_check(native, A):
    from scipy.linalg import expm

    eig, vec = np.linalg.eig(A)
    idx = int(np.argmax(eig.real))
    # Declared unit modal perturbation, not source initial waveform.
    v = vec[:, idx]
    x = np.real(v * np.exp(-1j * np.angle(v[np.argmax(abs(v))])))
    x = x / max(abs(x)) * 0.001
    independent = x.copy()
    step = expm(A * DT)
    peak_error = 0.0
    initial_norm = float(np.linalg.norm(x))
    modal_left = np.linalg.inv(vec)[idx]
    initial_modal = abs(modal_left @ x)
    expected_modal = math.exp(float(eig[idx].real) * 4000 * DT)
    for k in range(4000):
        x = rk4(lambda _t, q: native(q, 0.0), k * DT, x, DT)
        independent = step @ independent
        peak_error = max(peak_error, float(np.max(np.abs(x - independent))))
    return dict(
        native_ticks=4000,
        duration_s=0.25,
        max_native_expm_state_error=peak_error,
        modal_norm_ratio=float(np.linalg.norm(x) / initial_norm),
        modal_projection_ratio=float(abs(modal_left @ x) / initial_modal),
        expected_modal_envelope_ratio=expected_modal,
    )


def run(pdf):
    source_guard(pdf)
    results = []
    for name, ratio, scale, gain in BRANCHES:
        for mode in ("semi", "full", "blend"):
            native, A, B, err = models(ratio, scale, gain, mode)
            eig = np.linalg.eigvals(A)
            # Two output-port hypotheses, physical load speed and rotor-equivalent speed,
            # equivalent up to gear ratio; source amplitude units not specified.
            f, db = frf(A, B, 1.0)
            row = dict(
                branch=name,
                mode=mode,
                native_matrix_error=err,
                native_matrix_relative_error=err
                / max(float(np.max(np.abs(A))), float(np.max(np.abs(B)))),
                peak_Hz=f,
                peak_physical_load_speed_db=db,
                peak_rotor_equivalent_load_speed_db=db + 20 * math.log10(ratio),
                max_real_pole_rad_s=float(max(eig.real)),
                max_abs_pole_rad_s=float(max(abs(eig))),
                candidate_ode3_step_radius=float(
                    max(abs(1 + eig * DT + (eig * DT) ** 2 / 2 + (eig * DT) ** 3 / 6))
                ),
            )
            if mode in SOURCE_PEAKS:
                sf, sd = SOURCE_PEAKS[mode]
                row.update(
                    source_peak_Hz=sf,
                    source_peak_db=sd,
                    peak_frequency_error_Hz=f - sf,
                    physical_peak_db_error=db - sd,
                    rotor_equivalent_peak_db_error=db + 20 * math.log10(ratio) - sd,
                )
            if name.startswith("output_coordinate"):
                row.update(time_check(native, A))
            results.append(row)
    # Independent source Eq4 frequency branches using gear-side reflected motor inertia.
    frequencies = []
    for ratio in (1.0, N):
        ar = math.sqrt(KS / JL)
        res = math.sqrt(KS * (1 / (JM * ratio**2) + 1 / JL))
        frequencies.append(
            dict(
                ratio=ratio,
                antiresonance_rad_s=ar,
                resonance_rad_s=res,
                antiresonance_Hz=ar / (2 * math.pi),
                resonance_Hz=res / (2 * math.pi),
            )
        )
    wc = 74.7699
    # Eq12 center: source labels depth/width 2.5 & 10, ordering not explicit.
    s = 1j * wc
    notch = []
    for z1, z2 in ((10.0, 2.5), (2.5, 10.0)):
        F = (s * s + 2 * z2 * wc * s + wc**2) / (s * s + 2 * z1 * wc * s + wc**2)
        notch.append(
            dict(
                zeta_den=z1,
                zeta_num=z2,
                center_db=20 * math.log10(abs(F)),
                independent_center_db=20 * math.log10(z2 / z1),
            )
        )
    _, unit = ideal_joint(JM, JL, KS)
    gear = replace(unit, ratio=N)
    wm = 200 * math.tau / 60
    wl = wm / N
    return dict(
        rigid_speed_check=dict(
            source_motor_rpm=200,
            source_approx_load_rpm=2.4691,
            computed_load_rpm=200 / N,
            native_geared_strain_rate_rad_s=joint_terms([0, wm, 0, wl], gear)[2],
            native_literal_strain_rate_rad_s=joint_terms([0, wm, 0, wl], unit)[2],
        ),
        doi=DOI,
        source_sha256=PDF_SHA,
        source_url=PDF_URL,
        source_table1=dict(
            Jm_kg_m2=JM,
            Jl_kg_m2=JL,
            Ks_Nm_rad=KS,
            N=N,
            Kt_Nm_A=KT,
            kp=KP,
            kvp=KVP,
            kvi=KVI,
            T_s=T,
            solver_step_s=DT,
            LESO_rad_s=3000.0,
            notch_rad_s=wc,
        ),
        source_fig6_peaks=SOURCE_PEAKS,
        source_eq4=frequencies,
        branches=results,
        notch_order_hypotheses=notch,
        observer_port_gate=(
            "blocked: Eq1 motor torque to motor speed relative degree 1; Eq7 assigns torque gain "
            "to second derivative of motor speed; input/state definition unresolved"
        ),
        original_scientific_acceptance=False,
        hardware_acceptance=False,
    )


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--pdf", type=Path, required=True)
    p.add_argument("--output", type=Path, required=True)
    args = p.parse_args()
    args.output.write_text(
        json.dumps(run(args.pdf), indent=2, sort_keys=True, allow_nan=False) + "\n"
    )


if __name__ == "__main__":
    main()

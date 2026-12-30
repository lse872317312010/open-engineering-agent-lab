"""Liu Fig2 Scheme III null-line source audit and native excitation contrast."""

import argparse
import cmath
import hashlib
import json
import math
import os
import subprocess
import tempfile
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
PDF_SHA = "e339efb216a6a3a749e80cbe289913ddb115b83257989a96976008460ff0d6a5"
PMSM_SHA = "494ca5dd0bfeb062340ed3f2d67f814ad6afdd3f65e3fa44fcf35eb05e0e404f"
RK4_SHA = "093bd7a0374a262343661903f5908a4833d64a8906ba0d7c24ae35df684cbcae"
R0, PSI0, L0 = 0.373, 0.0776, 0.00324
R1, PSI1, L1 = 0.8953, 0.06704, 0.002433
P, J = 5, 0.8e-5
RATIO = (PSI0 - PSI1) / (R1 - R0)
# Original Fig2c visibly labeled axes and fixed reviewed bands in
# PDFp5, 300dpi crop (100,150)-(1280,1800).
DRIFT = (
    (5, 333, (1111, 1133), 330, (1430, 1445)),
    (10, 424, (1091, 1114), 420, (1449, 1465)),
    (15, 514, (1075, 1096), 510, (1466, 1482)),
    (19, 587, (1065, 1083), 583, (1478, 1494)),
)


def guard(pdf):
    p = Path(pdf)
    if p.resolve() != p.absolute() or not p.is_file() or p.stat().st_size != 2178487:
        raise ValueError("wrong Liu PDF")
    if hashlib.sha256(p.read_bytes()).hexdigest() != PDF_SHA:
        raise ValueError("wrong Liu PDF")
    for name, sha in (("src/oeal/models/pmsm.py", PMSM_SHA), ("src/oeal/multiphysics.py", RK4_SHA)):
        q = ROOT / name
        if q.resolve() != q or hashlib.sha256(q.read_bytes()).hexdigest() != sha:
            raise ValueError("reviewed native code differs")


def ink(im, x, lo, hi, top, bottom, vtop, vbottom):
    ys = np.flatnonzero((im[lo : hi + 1, x - 2 : x + 3] < 100).any(axis=1)) + lo
    if not len(ys) or min(ys) <= lo or max(ys) >= hi:
        raise ValueError("source trace absent/band-censored")

    def val(y):
        return vtop + (y - top) * (vbottom - vtop) / (bottom - top)

    return [val(int(max(ys)) + 3), val(int(min(ys)) - 3)]


def overlap(a, b):
    return a[0] <= b[1] and b[0] <= a[1]


def diff(a, b):
    return [a[0] - b[1], a[1] - b[0]]


def scaled(a, k):
    v = [x * k for x in a]
    return [min(v), max(v)]


def source(pdf):
    guard(pdf)
    from PIL import Image

    with tempfile.TemporaryDirectory() as td:
        prefix = str(Path(td) / "source")
        subprocess.run(
            ["pdftoppm", "-f", "5", "-l", "5", "-r", "300", "-png", str(pdf), prefix],
            check=True,
            capture_output=True,
        )
        im = np.asarray(Image.open(prefix + "-05.png").convert("L"))[150:1800, 100:1280]
    # Data-tip labels visually reviewed; confirm actual dark marker ink
    # (different time labels for R/L and psi, conditional plateau pairing).
    for x, y in ((499, 158), (470, 403), (470, 677), (242, 1147), (240, 1415)):
        if np.count_nonzero(im[y - 4 : y + 5, x - 4 : x + 5] < 100) < 10:
            raise ValueError("exact source data-tip marker absent")
    drift = []
    for t, xp, pband, xr, rband in DRIFT:
        psi = ink(im, xp, *pband, 1059, 1242, 0.15, 0.0)
        r = ink(im, xr, *rband, 1320, 1531, 4.0, -4.0)
        # Fig2c source start data tips equal nominal R0/psi0; predict
        # conditional null direction from independent Fig2a vs Table I.
        delta_r = [x - R0 for x in r]
        pred = [PSI0 + x for x in scaled(delta_r, -RATIO)]
        wrong = [PSI0 + x for x in scaled(delta_r, RATIO)]
        drift.append(
            dict(
                time_center_s=t,
                time_aperture_s=2 * 20 / 362,
                source_R_ohm=r,
                source_flux_Wb=psi,
                predicted_flux_Wb=pred,
                overlap=overlap(psi, pred),
                wrong_sign_flux_Wb=wrong,
                wrong_sign_overlap=overlap(psi, wrong),
                full_R_interval_negative=r[1] < 0,
            )
        )
    b = []
    # Fig2b line styles label paired estimator gain alternatives, not
    # independent measured voltage records. Read inter-branch differences.
    for x in (955, 1048, 1079):
        psi_s = ink(im, x, 150, 175, 119, 301, 0.079, 0.076)
        psi_d = ink(im, x, 194, 210, 119, 301, 0.079, 0.076)
        r_s = ink(im, x, 450, 470, 392, 568, 0.45, 0.25)
        r_d = ink(im, x, 424, 443, 392, 568, 0.45, 0.25)
        dphi = diff(psi_s, psi_d)
        dr = diff(r_d, r_s)
        pred = scaled(dr, RATIO)
        wrong = scaled(dr, -RATIO)
        b.append(
            dict(
                time_center_s=(x - 799) / 311,
                time_aperture_s=2 / 311,
                source_R_solid_ohm=r_s,
                source_R_dotted_ohm=r_d,
                source_flux_solid_Wb=psi_s,
                source_flux_dotted_Wb=psi_d,
                source_R_diff_ohm=dr,
                source_flux_diff_Wb=dphi,
                predicted_flux_diff_Wb=pred,
                overlap=overlap(dphi, pred),
                wrong_sign_overlap=overlap(dphi, wrong),
            )
        )
    return drift, b


def voltage(r, psi, L, wm, iq):
    w = P * wm
    return complex(-w * L * iq, r * iq + w * psi)


def native(r, psi, L, wm, volts, iq, step_q, dt):
    """Existing PMSM electrical derivative at prescribed constant rotor speed."""
    from oeal.models import MotorParameters, PMSMInput, PMSMState, state_derivative
    from oeal.multiphysics import rk4

    motor = MotorParameters(r, L, L, psi, P, J)
    u = complex(volts.real, volts.imag + step_q)
    command = PMSMInput(u.real, u.imag)
    x = np.array([0.0, iq])
    count = round(0.01 / dt)
    w = P * wm
    # Independent scalar complex closed form for nonsalient dq RL with emf.
    pole = complex(-r / L, -w)
    steady = (u - 1j * w * psi) / complex(r, w * L)
    initial = 1j * iq
    error = 0.0
    for k in range(count):
        x = rk4(
            lambda _t, z: state_derivative(
                PMSMState(float(z[0]), float(z[1]), wm), command, motor
            ).as_array()[:2],
            k * dt,
            x,
            dt,
        )
        ref = steady + (initial - steady) * cmath.exp(pole * (k + 1) * dt)
        error = max(error, abs(complex(*x) - ref))
    return dict(
        native_steps=count,
        terminal_current_A=[float(x[0]), float(x[1])],
        independent_max_error_A=float(error),
        steady_current_A=[steady.real, steady.imag],
    )


def report(pdf):
    drift, b = source(pdf)
    from oeal.models import MotorParameters

    rejected = []
    for a in drift:
        r = sum(a["source_R_ohm"]) / 2
        try:
            MotorParameters(r, L1, L1, sum(a["source_flux_Wb"]) / 2, P, J)
        except ValueError:
            rejected.append(True)
        else:
            rejected.append(False)
    wm = 300 * math.tau / 60
    iq = RATIO * P * wm
    v0 = voltage(R0, PSI0, L1, wm, iq)
    v1 = voltage(R1, PSI1, L1, wm, iq)
    cases = []
    for label, iq0, step in (
        ("null_equilibrium", iq, 0.0),
        ("held_voltage_step", iq, 1.0),
        ("held_current_2A", 2.0, 0.0),
        ("wrong_mechanical_ratio", RATIO * wm, 0.0),
    ):
        volts = voltage(R0, PSI0, L1, wm, iq0)
        rows = []
        for name, r, psi, L in (
            ("nominal_Rpsi_effective_L", R0, PSI0, L1),
            ("ill_converged", R1, PSI1, L1),
        ):
            coarse = native(r, psi, L, wm, volts, iq0, step, 40e-6)
            fine = native(r, psi, L, wm, volts, iq0, step, 20e-6)
            rows.append(dict(name=name, R_ohm=r, psi_Wb=psi, L_H=L, coarse=coarse, fine=fine))
        a, b0 = [complex(*x["fine"]["terminal_current_A"]) for x in rows]
        cases.append(
            dict(
                branch=label,
                conditional_iq_A=iq0,
                voltage_dq_V=[volts.real, volts.imag],
                added_q_voltage_V=step,
                terminal_current_difference_A=float(abs(a - b0)),
                baseline_fixed_point_voltage_difference_V=float(
                    abs(voltage(R1, PSI1, L1, wm, iq0) - volts)
                ),
                models=rows,
            )
        )
    # Literal nominal vs effective L alters d-axis voltage even at q-null point.
    literal_coarse = native(R0, PSI0, L0, wm, v0, iq, 0, 40e-6)
    literal_fine = native(R0, PSI0, L0, wm, v0, iq, 0, 20e-6)
    return dict(
        doi="10.1109/TIE.2010.2054055",
        source_sha256=PDF_SHA,
        source_nominal=dict(
            R_ohm=R0, psi_Wb=PSI0, L_H=L0, pole_pairs=P, rated_rpm=400, rated_current_A=4
        ),
        source_fig2a_tips=dict(
            R_ohm=R1, R_time_s=0.7166, psi_Wb=PSI1, psi_time_s=0.8, L_H=L1, L_time_s=0.7166
        ),
        source_operating_speed_rpm=None,
        source_operating_iq_A=None,
        conditional_null_ratio_A_per_elec_rad_s=RATIO,
        source_fig2c_held=drift,
        source_fig2b_held=b,
        negative_R_physical_rejected=rejected,
        conditional_rpm=300,
        conditional_electrical_rad_s=P * wm,
        conditional_iq_A=iq,
        conditional_iq_at_rated_rpm_A=RATIO * P * 400 * math.tau / 60,
        common_effective_L_H=L1,
        source_nominal_L_H=L0,
        conditional_null_voltage_difference_V=abs(v1 - v0),
        native_cases=cases,
        literal_nominal_L_negative=dict(
            expected_d_voltage_difference_V=voltage(R0, PSI0, L0, wm, iq).real - v0.real,
            coarse=literal_coarse,
            fine=literal_fine,
        ),
        original_scientific_acceptance=False,
        hardware_acceptance=False,
    )


def publish(pdf, out):
    out = Path(out).absolute()
    if out.resolve() != out or out.exists() or out.is_symlink():
        raise FileExistsError("fresh output required")
    data = json.dumps(report(pdf), sort_keys=True, indent=2, allow_nan=False) + "\n"
    tmp = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w", encoding="utf-8", dir=out.parent, delete=False
        ) as f:
            tmp = Path(f.name)
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
        os.link(tmp, out)
    finally:
        if tmp is not None:
            tmp.unlink(missing_ok=True)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--pdf", type=Path, required=True)
    p.add_argument("--output", type=Path, required=True)
    a = p.parse_args()
    publish(a.pdf, a.output)


if __name__ == "__main__":
    main()

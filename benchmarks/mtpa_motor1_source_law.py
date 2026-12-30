"""Motor1 original source fitted MTPA law, common-plant torque and voltage limits."""

import argparse
import hashlib
import json
import math
import os
import tempfile
from pathlib import Path

import numpy as np

from oeal.models.pmsm import (
    MotorParameters,
    PMSMInput,
    PMSMState,
    electromagnetic_torque,
    state_derivative,
)
from oeal.multiphysics import rk4

ROOT = Path(__file__).resolve().parents[1]
DOI = "10.3390/electronics13040699"
PDF_SHA = "bf2a3da6c81d6299ed23a45bb5883139721e6dc25e6961dbaeb45fedca948d8b"
PMSM_SHA = "494ca5dd0bfeb062340ed3f2d67f814ad6afdd3f65e3fa44fcf35eb05e0e404f"
CORE_SHA = "093bd7a0374a262343661903f5908a4833d64a8906ba0d7c24ae35df684cbcae"
A, B, C, D, E = -4.621e-5, -8.841e-4, 0.04907, -0.00829, 0.4394
POLES, IMAX, UDC = 3, 12.0, 200.0
UMAX = UDC / math.sqrt(3)
VARIANTS = {
    "fixed_intercepts": (0.0, 0.0, C, 0.0, E),
    "fixed_iq2_flux": (0.0, 0.0, A * 4 + B * 2 + C, 0.0, 0.4214),
    "fixed_nominal": (0.0, 0.0, 0.0471, 0.0, 0.424),
    "Lq_only_intercept": (A, B, C, 0.0, E),
    "Lq_only_iq2_flux": (A, B, C, 0.0, 0.4214),
    "Lq_and_PM": (A, B, C, D, E),
}
LD = {"identified": 0.02624, "nominal": 0.0241}
RESIST = {"identified": 0.84, "nominal": 0.78}


def digest(path):
    p = Path(path).absolute()
    if p.resolve() != p or not p.is_file():
        raise ValueError("exact unlinked source required")
    return hashlib.sha256(p.read_bytes()).hexdigest()


def fits(q, coeff):
    if not math.isfinite(q) or not 0 <= q <= IMAX:
        raise ValueError("outside conditional positive q amplitude cap")
    a, b, c, d, e = coeff
    lq = a * q * q + b * q + c
    pm = d * q + e
    if lq <= 0 or pm <= 0:
        raise ValueError("nonpositive inferred source parameter")
    return lq, pm


def torque(d, q, ld, coeff):
    lq, pm = fits(q, coeff)
    return 1.5 * POLES * (pm * q + (ld - lq) * d * q)


def source_eq20(d, q, ld, coeff):
    a, b, c, k, e = coeff
    return (
        (ld - 3 * a * q * q - 2 * b * q - c) * d * d
        + (2 * k * q + e) * d
        - ld * q * q
        + a * q**4
        + b * q**3
        + c * q * q
    )


def root_q(q, ld, coeff):
    a, b, c, k, e = coeff
    aa = ld - 3 * a * q * q - 2 * b * q - c
    bb = 2 * k * q + e
    cc = -ld * q * q + a * q**4 + b * q**3 + c * q * q
    disc = bb * bb - 4 * aa * cc
    if disc <= 0 or bb + math.sqrt(disc) <= 0:
        raise ValueError("source negative root invalid")
    return -2 * cc / (bb + math.sqrt(disc))


def optimum(radius, ld, coeff):
    if not math.isfinite(radius) or not 0 < radius <= IMAX:
        raise ValueError("outside conditional 12 A amplitude circle")

    def f(theta):
        return source_eq20(-radius * math.sin(theta), radius * math.cos(theta), ld, coeff)

    lo, hi = 0.0, math.pi / 2
    if not f(lo) > 0 or not f(hi) < 0:
        raise ValueError("source root not bracketed")
    for _ in range(55):
        m = (lo + hi) / 2
        if f(m) > 0:
            lo = m
        else:
            hi = m
    theta = (lo + hi) / 2
    d, q = -radius * math.sin(theta), radius * math.cos(theta)
    root_error = abs(root_q(q, ld, coeff) - d)
    # Independent full positive-q semicircle finite grid, not Eq20 root reuse.
    angles = np.linspace(-math.pi / 2, math.pi / 2, 8193)
    x = -radius * np.sin(angles)
    y = radius * np.cos(angles)
    a, b, c, k, e = coeff
    t = 1.5 * POLES * ((k * y + e) * y + (ld - (a * y * y + b * y + c)) * x * y)
    exact = torque(d, q, ld, coeff)
    grid = float(np.max(t))
    eps = 1e-5

    def direct(th):
        return torque(-radius * math.sin(th), radius * math.cos(th), ld, coeff)

    derivative = (direct(theta + eps) - direct(theta - eps)) / (2 * eps)
    if root_error > 1e-10 or exact + 1e-9 < grid:
        raise ValueError("source law and sampled optimum differ")
    return dict(
        current_A=[d, q],
        reference_model_torque_Nm=exact,
        finite_grid_lower_bound_Nm=grid,
        root_formula_error_A=root_error,
        independent_angular_derivative_Nm_rad=derivative,
    )


def actual_params(q, ld, r):
    lq, pm = fits(q, VARIANTS["Lq_and_PM"])
    return MotorParameters(r, ld, lq, pm, POLES, 1.0)


def common_plant(d, q, ld, r, speed):
    par = actual_params(q, ld, r)
    wm = speed * math.tau / 60
    we = POLES * wm
    v = np.array([r * d - we * par.q_inductance_h * q, r * q + we * (ld * d + par.flux_linkage_wb)])
    te = electromagnetic_torque(PMSMState(d, q, wm), par)
    direct = torque(d, q, ld, VARIANTS["Lq_and_PM"])
    der = state_derivative(PMSMState(d, q, wm), PMSMInput(float(v[0]), float(v[1]), te), par)
    return dict(
        torque_Nm=te,
        independent_torque_error_Nm=abs(te - direct),
        voltage_peak_V=float(np.linalg.norm(v)),
        voltage_feasible=bool(np.linalg.norm(v) <= UMAX + 1e-8),
        equilibrium_current_derivative_A_s=max(abs(der.id_a), abs(der.iq_a)),
    )


def local_clamp(d, q, ld, r, speed):
    # Frozen fitted params at declared initial operating point; no differential saturation inferred.
    par = actual_params(q, ld, r)
    wm = speed * math.tau / 60
    we = POLES * wm
    v = np.array([r * d - we * par.q_inductance_h * q, r * q + we * (ld * d + par.flux_linkage_wb)])
    raw = float(np.linalg.norm(v))
    v *= min(1.0, UMAX / raw)
    x = np.array([d, q])
    init = x.copy()

    def rhs(_t, i):
        s = PMSMState(float(i[0]), float(i[1]), wm)
        y = state_derivative(s, PMSMInput(float(v[0]), float(v[1]), 0.0), par)
        return np.array([y.id_a, y.iq_a])

    for k in range(2):
        x = rk4(rhs, k * 50e-6, x, 50e-6)
    # Independent affine 3x3 matrix-exponential series on held dq frame.
    lq = par.q_inductance_h
    mat = np.array(
        [
            [-r / ld, we * lq / ld, v[0] / ld],
            [-we * ld / lq, -r / lq, (v[1] - we * par.flux_linkage_wb) / lq],
            [0.0, 0.0, 0.0],
        ]
    )
    m = mat * 100e-6
    base = np.array([d, q, 1.0])
    exact = base.copy()
    term = base.copy()
    for k in range(1, 35):
        term = m @ term / k
        exact += term
    return dict(
        speed_rpm=speed,
        requested_voltage_V=raw,
        applied_voltage_V=float(np.linalg.norm(v)),
        current_change_A=(x - init).tolist(),
        independent_difference_A=float(np.max(abs(x - exact[:2]))),
        native_steps=2,
    )


def run(pdf):
    if digest(pdf) != PDF_SHA or Path(pdf).stat().st_size != 2373937:
        raise ValueError("exact source PDF differs")
    if (
        digest(ROOT / "src/oeal/models/pmsm.py") != PMSM_SHA
        or digest(ROOT / "src/oeal/multiphysics.py") != CORE_SHA
    ):
        raise ValueError("reviewed native code differs")
    records = []
    for ref_name, ref_ld in LD.items():
        for radius in np.arange(0.5, 12.01, 0.5):
            radius = float(radius)
            refs = {k: optimum(radius, ref_ld, coeff) for k, coeff in VARIANTS.items()}
            for plant_name, plant_ld in LD.items():
                r = RESIST[plant_name]
                cases = {}
                for name, ref in refs.items():
                    d, q = ref["current_A"]
                    cases[name] = dict(
                        reference=ref,
                        plant_cases={
                            str(speed): common_plant(d, q, plant_ld, r, speed)
                            for speed in (0, 600, 800)
                        },
                    )
                actual = {k: v["plant_cases"]["0"]["torque_Nm"] for k, v in cases.items()}
                gains = {
                    k: 100 * (actual["Lq_and_PM"] / v - 1)
                    for k, v in actual.items()
                    if k != "Lq_and_PM"
                }
                records.append(
                    dict(
                        reference_Ld=ref_name,
                        common_plant=plant_name,
                        peak_current_A=radius,
                        cases=cases,
                        gain_full_percent=gains,
                    )
                )
    # Greatest conditional requested voltage; rated bus is not Fig10 bus claim.
    candidates = []
    for row in records:
        for name, c in row["cases"].items():
            for speed, p in c["plant_cases"].items():
                candidates.append((p["voltage_peak_V"], row, name, int(speed)))
    worst, row, name, speed = max(candidates, key=lambda x: x[0])
    d, q = row["cases"][name]["reference"]["current_A"]
    probe = local_clamp(d, q, LD[row["common_plant"]], RESIST[row["common_plant"]], speed)
    control = local_clamp(d, q, LD[row["common_plant"]], RESIST[row["common_plant"]], 0)
    high = [x for x in records if x["peak_current_A"] > 9]
    max_gain = max(
        x["gain_full_percent"][k]
        for x in high
        for k in ("fixed_intercepts", "fixed_iq2_flux", "fixed_nominal")
    )
    return dict(
        doi=DOI,
        source_pdf_sha256=PDF_SHA,
        benchmark_sha256=digest(__file__),
        pmsm_sha256=PMSM_SHA,
        core_sha256=CORE_SHA,
        source_motor1_fit=dict(a=A, b=B, c=C, d=D, e=E),
        source_motor1_measured_at_iq2_pm_Wb=0.4214,
        fit_iq2_pm_Wb=fits(2.0, VARIANTS["Lq_and_PM"])[1],
        fit_iq2_Lq_H=fits(2.0, VARIANTS["Lq_and_PM"])[0],
        source_rated_current_A=12.0,
        source_rated_current_peak_or_rms_unknown=True,
        conditional_peak_current_cap_A=IMAX,
        source_rated_bus_V=UDC,
        source_rated_speed_rpm=800,
        source_pole_pairs=POLES,
        source_fit_scope_actual_unknown=True,
        source_Fig10_speed_unknown=True,
        source_reported_gain_above_9A_percent=2.1,
        max_calculated_gain_high_current_percent=max_gain,
        source_2p1_gain_match=math.isclose(max_gain, 2.1, abs_tol=0.05),
        conditional_voltage_limit_V=UMAX,
        reference_MTPA_ld_H=LD,
        common_plant_R_ohm=RESIST,
        records=records,
        local_clamp=dict(
            reference_Ld=row["reference_Ld"],
            plant=row["common_plant"],
            peak_current_A=row["peak_current_A"],
            variant=name,
            worst_voltage_V=worst,
            clipped_probe=probe,
            zero_speed_control=control,
        ),
        source_optimizer_or_hardware_reproduced=False,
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
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--pdf", required=True)
    p.add_argument("--output", required=True)
    a = p.parse_args()
    if Path(a.output).exists() or Path(a.output).is_symlink():
        raise ValueError("fresh output required")
    write_fresh(a.output, run(a.pdf))


if __name__ == "__main__":
    main()

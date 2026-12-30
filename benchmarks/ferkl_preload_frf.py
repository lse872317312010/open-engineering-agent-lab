"""Ferkl 2026 source-scoped local small-signal FRF and finite-window negative gate."""

import argparse
import hashlib
import json
from pathlib import Path

import numpy as np

from oeal.multiphysics import rk4

DOI = "10.3390/machines14121511"
SOURCE = "https://mdpi-res.com/d_attachment/machines/machines-14-01511/article_deploy/machines-14-01511.pdf?version=1797607410"
MASS = np.array([0.2, 0.2, 5.74])
PARAMS = [(21200.0, 20700.0, 0.0087, 0.0084, 0.0707), (21400.0, 20400.0, 0.0063, 0.0059, 0.0676)]
RATIO = 9.3018
RPM_SCALE = 60 / (2 * np.pi * RATIO)
B = 112.0
EXP = -0.0905
# Rows of relative branch deformation, fixed motor-side coordinates.
INCIDENCE = np.array([[1.0, 0.0, -1.0], [0.0, 1.0, -1.0]])


def torque(theta, p):
    kr, kl, ar, al, rho = p
    return (
        np.logaddexp(0, rho * kr * (theta - ar)) - np.logaddexp(0, -rho * kl * (theta + al))
    ) / rho


def slope(theta, p):
    kr, kl, ar, al, rho = p
    return kr * np.exp(-np.logaddexp(0, -rho * kr * (theta - ar))) + (
        kl * np.exp(-np.logaddexp(0, rho * kl * (theta + al)))
    )


def invert(target, p):
    lo, hi = -0.1, 0.1
    if not torque(lo, p) < target < torque(hi, p):
        raise ValueError("outside bracket")
    for _ in range(60):
        mid = (lo + hi) / 2
        if torque(mid, p) < target:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


def operating_point(fraction, sign):
    p = 257 * fraction / 2
    target = np.array([sign * p, -sign * p])
    theta = np.array([invert(t, a) for t, a in zip(target, PARAMS, strict=True)])
    stiffness = np.array([slope(t, a) for t, a in zip(theta, PARAMS, strict=True)])
    damping = B * np.exp(EXP * abs(target))
    return target, theta, stiffness, damping


def matrices(k, b):
    return INCIDENCE.T @ np.diag(k) @ INCIDENCE, INCIDENCE.T @ np.diag(b) @ INCIDENCE


def sweep(k, b, hz):
    w = 2 * np.pi * hz
    kk, bb = matrices(k, b)
    dyn = (
        kk[None, :, :]
        + 1j * w[:, None, None] * bb[None, :, :]
        - w[:, None, None] ** 2 * np.diag(MASS)
    )
    force = np.broadcast_to([1.0, 1.0, 0.0], (len(hz), 3))[..., None]
    x = np.linalg.solve(dyn, force)[..., 0]
    # Independent elimination of the two motor nodes for table displacement.
    z = k[None, :] + 1j * w[:, None] * b[None, :]
    a = z - w[:, None] ** 2 * MASS[:2]
    table = (z / a).sum(axis=1) / (z.sum(axis=1) - w * w * MASS[2] - (z * z / a).sum(axis=1))
    independent = np.c_[(1 + z * table[:, None]) / a, table]
    error = float(np.max(abs(x - independent) / np.maximum(abs(x), 1e-15)))
    return RPM_SCALE * 1j * w[:, None] * x, error, x


def finite_run(k, b, f, amplitude, dt):
    from scipy.linalg import expm

    # Linear source operating point with 2s zero-perturbation start, not settled FRF.
    # Use native RK4 on 3-branch graph adapter. Reference exact augmented
    # matrix exponential includes the sine generator.
    kk, bb = matrices(k, b)
    a = np.zeros((8, 8))
    a[:3, 3:6] = np.eye(3)
    a[3:6, :3] = -kk / MASS[:, None]
    a[3:6, 3:6] = -bb / MASS[:, None]
    a[3:6, 6] = np.array([amplitude, amplitude, 0]) / MASS
    a[6, 7] = 2 * np.pi * f
    a[7, 6] = -2 * np.pi * f
    step = expm(a * dt)
    x = np.r_[np.zeros(7), 1.0]
    oracle = x.copy()
    vals = []
    maxerr = 0.0
    ticks = round(2 / dt)
    for i in range(ticks):
        x = rk4(lambda _t, y: a @ y, i * dt, x, dt)
        oracle = step @ oracle
        maxerr = max(maxerr, float(np.max(abs(x - oracle))))
        if i >= ticks // 2:
            vals.append([x[6], x[7], RPM_SCALE * x[3], RPM_SCALE * x[5]])
    vv = np.array(vals)
    fit = np.linalg.lstsq(vv[:, :2], vv[:, 2:], rcond=None)[0]
    mag = np.hypot(fit[0], fit[1]) / amplitude
    return dict(
        frequency_hz=f,
        amplitude_nm_per_motor=amplitude,
        steps=ticks,
        dt_s=dt,
        fit_window_s=[1, 2],
        master_rpm_per_nm=float(mag[0]),
        table_rpm_per_nm=float(mag[1]),
        native_exact_max_abs_mixed_units=maxerr,
    )


def run():
    hz = np.arange(5.0, 400.001, 0.01)
    rows = []
    for frac in range(1, 8):
        for sign in (1, -1):
            t, theta, k, b = operating_point(frac / 10, sign)
            g, e, x = sweep(k, b, hz)
            db = 20 * np.log10(abs(g[:, 0]))
            # First antiresonance before first major resonance; use the fixed
            # 5--80Hz band rather than an unlabelled global maximum.
            band = np.where((hz >= 20) & (hz <= 80))[0]
            peak = int(band[np.argmax(db[band])])
            anti = int(np.argmin(db[:peak]))
            at100 = int(np.argmin(abs(hz - 100.0)))
            coarse = np.arange(5.0, 401.0, 1.0)
            cg, _, _ = sweep(k, b, coarse)
            cband = np.where((coarse >= 20) & (coarse <= 80))[0]
            cp = int(cband[np.argmax(abs(cg[cband, 0]))])
            fd = (
                np.array(
                    [
                        torque(v + 1e-8, p) - torque(v - 1e-8, p)
                        for v, p in zip(theta, PARAMS, strict=True)
                    ]
                )
            ) / (2e-8)
            rows.append(
                dict(
                    preload_fraction=frac / 10,
                    master_bias_sign=sign,
                    equilibrium_torque_nm=t.tolist(),
                    deformation_rad=theta.tolist(),
                    slope_nm_per_rad=k.tolist(),
                    damping_nm_s_per_rad=b.tolist(),
                    max_equilibrium_error_nm=float(
                        max(
                            abs(
                                np.array([torque(v, p) for v, p in zip(theta, PARAMS, strict=True)])
                                - t
                            )
                        )
                    ),
                    derivative_check_relative=float(max(abs(fd - k) / k)),
                    independent_relative_frf_error=e,
                    antiresonance_hz=float(hz[anti]),
                    peak_hz=float(hz[peak]),
                    peak_db=float(db[peak]),
                    coarse_1hz_peak_hz=float(coarse[cp]),
                    coarse_1hz_peak_db=float(20 * np.log10(abs(cg[cp, 0]))),
                    at100hz_db=float(db[at100]),
                    master_peak_rpm_per_nm=float(abs(g[peak, 0])),
                    actual_table_at_master_peak_rpm_per_nm=float(abs(g[peak, 2])),
                    total_torque_wrong_peak_db=float(db[peak] - 20 * np.log10(2)),
                    unreflected_wrong_peak_db=float(db[peak] + 20 * np.log10(RATIO)),
                    estimated_linear_branch_elastic_torque_swing_nm=(
                        abs(k * (INCIDENCE @ x[peak]))
                    ).tolist(),
                )
            )
    _, _, k, b = operating_point(0.7, 1)
    high = next(r for r in rows if r["preload_fraction"] == 0.7 and r["master_bias_sign"] == 1)
    finite = [finite_run(k, b, high["peak_hz"], 1.0, dt) for dt in (1e-4, 2.5e-5)]
    result = dict(
        doi=DOI,
        publisher_pdf_version=SOURCE,
        source_pdf_sha256=None,
        source_status="exact_versioned_publisher_pdf_text_and_figures_read",
        table3_parameter_sha256=hashlib.sha256(
            json.dumps([MASS.tolist(), PARAMS, B, EXP, RATIO], separators=(",", ":")).encode()
        ).hexdigest(),
        inertia_kg_m2=MASS.tolist(),
        parameters=PARAMS,
        shaft_damping_coefficient=B,
        shaft_damping_exponent=EXP,
        ratio=RATIO,
        source_scope="Table3 motor-side coordinates. Half difference symmetric preload "
        "assumption corroborated by Fig8; Eq5 at DC. Fig9 finite excitation; "
        "published high-preload curves visibly below 0dB. No raw logs or figure fit.",
        native_scope="Existing OEAL RK4 with local three-inertia graph adapter; "
        "native joint_rhs only two inertia, not reused as equivalent 3-DOF. "
        "2s finite linear transient; not authors nonlinear LPF integration.",
        per_motor_torque_nm=1.0,
        frf_points=len(hz) * len(rows),
        rows=rows,
        finite_native=finite,
        scientific_acceptance="not_evaluated",
        hardware_acceptance=False,
    )
    if max(r["independent_relative_frf_error"] for r in rows) > 1e-8:
        raise ValueError("independent FRF mismatch")
    if high["peak_db"] < 20 or finite[-1]["native_exact_max_abs_mixed_units"] > 1e-6:
        raise ValueError("negative gate or native-reference mismatch")
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args(argv)
    if args.out.exists() or args.out.is_symlink():
        raise ValueError("output must be fresh")
    result = run()
    args.out.write_text(json.dumps(result, indent=2) + "\n")


if __name__ == "__main__":
    main()

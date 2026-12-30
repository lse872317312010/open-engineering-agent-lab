"""Kircanski/Goldenberg restrained torque FRF: exact Fig.14 source audit."""

import argparse
import hashlib
import itertools
import json
import math
from pathlib import Path

import numpy as np

from oeal.models import MotorParameters
from oeal.multiphysics import JointParameters, joint_rhs, joint_terms

PDF_SHA = "8c6b837c727dfae9ad005ba7f00b4d56cf3e84de5b38713d5d15921b99de76c6"
N = 50.0
JM = 8e-6
BM = 6.4e-4
# Fig11 displayed stiffness span (Nm/degree), intentionally rounded outward.
K_DEG = (19.0, 36.0)


def f_box(x, margin=8):
    return [10 ** (3 * (q - 429) / 1048) for q in (x - margin, x + margin)]


def mag_box(lo, hi, pad=6):
    # The common ordinate is scaled magnitude [dB]*5, NOT unscaled dB.
    return [(323 - hi - pad) * 20 / (323 - 212) / 5, (323 - lo + pad) * 20 / (323 - 212) / 5]


def second_order_normalized(f, fn, zeta):
    q = f / fn
    return 1 / (1 - q * q + 2j * zeta * q)


def ideal_restrained_response(f, k, bm=BM):
    # Normalize flexspline torque by N*motor torque; C-end output adds
    # constant (N+1)/N. This keeps unknown source gain separate.
    s = 2j * math.pi * f
    return k / (N * N * JM * s * s + N * N * bm * s + k)


def native_restrained_response(f, k, bm=BM):
    # Native mechanical plant, exact source-equivalent coordinates for
    # F-end grounded; external ideal reaction holds load q and speed zero.
    # Electrical parameters below are inactive placeholders.
    motor = MotorParameters(1.0, 0.001, 0.001, 0.001, 1, JM, bm)
    ratio = N + 1
    p = JointParameters(
        ratio=ratio,
        load_inertia_kg_m2=0.013,
        stiffness_nm_per_rad=k * (ratio / N) ** 2,
        damping_nms=0.0,
        motor_coulomb_nm=0.0,
        load_coulomb_nm=0.0,
        load_viscous_nms=0.0,
        transmission_error_rad=0.0,
    )

    def native(x, u):
        state = np.array([x[0], x[1], 0.0, 0.0])
        tau = joint_terms(state, p)[3]
        rhs = joint_rhs(state, motor, p, u, tau)
        if max(abs(rhs[2:])) > 1e-12:
            raise ValueError("ideal restraining reaction did not hold")
        return rhs[:2], tau

    matrix = np.column_stack([native(np.eye(2)[j], 0.0)[0] for j in range(2)])
    b = native(np.zeros(2), 1.0)[0]
    c = np.array([native(np.eye(2)[j], 0.0)[1] for j in range(2)])
    return c @ np.linalg.solve(2j * math.pi * f * np.eye(2) - matrix, b) / ratio


def run(pdf):
    if hashlib.sha256(pdf.read_bytes()).hexdigest() != PDF_SHA:
        raise ValueError("exact authorized source required")
    import fitz

    with fitz.open(pdf) as doc:
        if len(doc) != 26:
            raise ValueError("unreviewed source edition")
        pix = doc[16].get_pixmap(matrix=fitz.Matrix(3, 3), colorspace=fitz.csGRAY)
        a = np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.height, pix.width)
    if a.shape != (2322, 1728):
        raise ValueError("unreviewed source raster")
    # Visually identified solid measured magnitude near 2Hz and peak,
    # and phase crossing near -90deg. Check actual ink at source locations.
    for x, y0, y1 in ((550, 352, 354), (901, 241, 244), (975, 806, 812)):
        if np.count_nonzero(a[y0 : y1 + 1, x - 2 : x + 3] < 100) < 4:
            raise ValueError("missing source FRF feature")
    low_f = f_box(550)
    peak_f = f_box(901)
    fn = f_box(975, 10)
    low_gain = mag_box(352, 354)
    peak_gain = mag_box(241, 244)
    measured_rel = [peak_gain[0] - low_gain[1], peak_gain[1] - low_gain[0]]
    # For a no-zero positive-gain second-order oscillator, the -90deg
    # crossing is fn; the resonance ratio defines damping zeta.
    # This is a diagnostic hypothesis, not inferred author coefficients.
    zetas = []
    predicted = []
    required_k = []
    required_b = []
    for fp, fc, fl in itertools.product(peak_f, fn, low_f):
        if fp >= fc:
            raise ValueError("invalid second-order peak ordering")
        z = math.sqrt((1 - (fp / fc) ** 2) / 2)
        zetas.append(z)
        predicted.append(
            20
            * math.log10(
                abs(second_order_normalized(fp, fc, z) / second_order_normalized(fl, fc, z))
            )
        )
        kr = N * N * JM * (2 * math.pi * fc) ** 2
        required_k.append(kr)
        required_b.append(2 * z * math.sqrt(kr * N * N * JM))
    # Conservative independent interval in zeta and normalized low frequency.
    # In this band the denominator 2*z*sqrt(1-z²) increases with z,
    # and the low-frequency numerator decreases with q and increases with z.
    zlo, zhi = min(zetas), max(zetas)
    qlo, qhi = low_f[0] / fn[1], low_f[1] / fn[0]
    if not 0 < zlo <= zhi < 1 / math.sqrt(2) or not 0 < qlo <= qhi < math.sqrt(1 - 2 * zhi * zhi):
        raise ValueError("outside monotone interval domain")
    relative_bound = [
        20
        * math.log10(
            math.hypot(1 - qhi * qhi, 2 * zlo * qhi) / (2 * zhi * math.sqrt(1 - zhi * zhi))
        ),
        20
        * math.log10(
            math.hypot(1 - qlo * qlo, 2 * zhi * qlo) / (2 * zlo * math.sqrt(1 - zlo * zlo))
        ),
    ]
    # Independent source parameter bound and generated native port response.
    # Fig11 degree units must convert to radian, never use Nm/deg as Nm/rad.
    cases = []
    max_error = 0.0
    for k_deg in K_DEG:
        k = k_deg * 180 / math.pi
        for label, bref, bm in (
            ("coordinate_correct_N_squared", N * N * BM, BM),
            ("printed_N_reflection_sensitivity", N * BM, BM / N),
        ):
            f0 = math.sqrt(k / (N * N * JM)) / (2 * math.pi)
            z = bref / (2 * math.sqrt(k * N * N * JM))
            fp = f0 * math.sqrt(1 - 2 * z * z)
            rel = 20 * math.log10(
                abs(
                    ideal_restrained_response(fp, k, bm)
                    / ideal_restrained_response(sum(low_f) / 2, k, bm)
                )
            )
            for f in (2.0, 10.0, 20.0, 25.0, 35.0, 50.0, 100.0):
                max_error = max(
                    max_error,
                    abs(native_restrained_response(f, k, bm) - ideal_restrained_response(f, k, bm)),
                )
            cases.append(
                {
                    "k_deg": k_deg,
                    "k_nm_rad": k,
                    "damping_branch": label,
                    "reflected_b_nms": bref,
                    "fn_hz": f0,
                    "resonance_hz": fp,
                    "normalized_peak_relative_low_db": rel,
                    "overlap_source_peak_frequency": peak_f[0] <= fp <= peak_f[1],
                }
            )
    return {
        "schema": "oeal.classic-kircanski-fig14/1",
        "doi": "10.1177/027836499701600207",
        "source_sha256": PDF_SHA,
        "source_scope": "stiff-contact Fig14; source says >100Hz unreliable",
        "display_low_frequency_hz_interval": low_f,
        "display_peak_frequency_hz_interval": peak_f,
        "display_minus90_frequency_hz_interval": fn,
        "display_peak_db_interval": peak_gain,
        "display_low_db_interval": low_gain,
        "display_relative_peak_db_interval": measured_rel,
        "ideal_second_order_zeta_interval": [min(zetas), max(zetas)],
        "ideal_second_order_relative_peak_corner_sensitivity_db": [min(predicted), max(predicted)],
        "ideal_second_order_relative_peak_db_interval": relative_bound,
        "ideal_second_order_overlap_display": measured_rel[0] <= relative_bound[1]
        and relative_bound[0] <= measured_rel[1],
        "conditional_inferred_k_nm_rad_interval": [min(required_k), max(required_k)],
        "conditional_inferred_reflected_b_nms_interval": [min(required_b), max(required_b)],
        "conditional_native_cases": cases,
        "native_frequency_response_checks": 28,
        "native_independent_complex_ratio_max_error": float(max_error),
        "hardware_acceptance": False,
        "original_experiment_reproduction": False,
    }


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source-pdf", required=True, type=Path)
    p.add_argument("--out", required=True, type=Path)
    args = p.parse_args()
    args.out.write_text(
        json.dumps(run(args.source_pdf), indent=2, sort_keys=True, allow_nan=False) + "\n"
    )


if __name__ == "__main__":
    main()

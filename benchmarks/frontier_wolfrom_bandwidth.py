"""Source-conditioned Wolfrom lossless two-inertia motor-side sensing audit."""

import argparse
import hashlib
import inspect
import json
import math
from pathlib import Path
from types import SimpleNamespace

import numpy as np

from oeal.multiphysics import JointParameters, joint_rhs

DOI = "10.3389/frobt.2026.1793978"
PDF = "https://www.frontiersin.org/journals/robotics-and-ai/articles/10.3389/frobt.2026.1793978/pdf"
JOINT_RHS_SOURCE_SHA = "093bd7a0374a262343661903f5908a4833d64a8906ba0d7c24ae35df684cbcae"
PDF_SHA = "05742eb7844e30ad05a354fc09d39b0346e6081d3fd43cf32a1ecdace5aa3439"
GEARS = (50, 100, 222)
ALPHAS = (1, 10, 50, 100, 222, 300)
K = 1e4
JL = 1.0
Q3 = 1 / math.sqrt(2.0)


def sha(b):
    return hashlib.sha256(b).hexdigest()


def canonical(o):
    return (json.dumps(o, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()


def source(path):
    p = Path(path).absolute()
    if not p.is_file() or p.resolve() != p or p.stat().st_size != 1838339:
        raise ValueError("Wolfrom exact source PDF missing, linked or wrong size")
    if sha(p.read_bytes()) != PDF_SHA:
        raise ValueError("Wolfrom source PDF identity differs")


def plant(i, jm, jl=JL, k=K, c=0.0):
    motor = SimpleNamespace(inertia_kg_m2=jm, viscous_friction_nms=0.0)
    joint = JointParameters(
        ratio=float(i),
        load_inertia_kg_m2=jl,
        stiffness_nm_per_rad=k,
        damping_nms=c,
        motor_coulomb_nm=0.0,
        load_coulomb_nm=0.0,
        load_viscous_nms=0.0,
        transmission_error_rad=0.0,
    )

    def rhs(x, um, ud):
        return joint_rhs(x, motor, joint, um, ud)

    a = np.column_stack([rhs(x, 0.0, 0.0) for x in np.eye(4)])
    zero = np.zeros(4)
    b = np.column_stack([rhs(zero, 1.0, 0.0), rhs(zero, 0.0, 1.0)])
    return rhs, a, b


def poles(i, jm, jl=JL, k=K):
    return math.sqrt(k / jl), math.sqrt(k * (1 / jl + 1 / (i * i * jm)))


def formula(i, jm, w, jl=JL, k=K):
    s = 1j * w
    den = i * i * jm * jl * s * s + k * (i * i * jm + jl)
    if abs(den) < 1e-13 * k * (i * i * jm + jl):
        raise ValueError("undamped non-decaying elastic resonance")
    f = i * i * (jl * s * s + k) / den
    backward = i * i * k / den
    return np.array([f, -backward / i])


def independent_state(i, jm, w, um, ud, jl=JL, k=K, c=0.0):
    # Solve mechanical angular displacement phasors with opposing load torque.
    s = 1j * w
    spring = k + c * s
    z = np.linalg.solve(
        np.array(
            [[jm * s * s + spring / i**2, -spring / i], [-spring / i, jl * s * s + spring]],
            dtype=complex,
        ),
        np.array([um, -ud]),
    )
    return np.array([z[0], s * z[0], z[1], s * z[1]])


def native_transfer(a, b, w):
    state = np.linalg.solve(1j * w * np.eye(4) - a, b)
    return a[1] @ state + b[1]


def crossing(i, jm, jl=JL, k=K):
    # First forward magnitude-down crossing below antiresonance; backward high side.
    r = jl / (i * i * jm)
    fw = math.sqrt(k / jl * (1 - Q3) / (1 - Q3 / (1 + r)))
    bw = math.sqrt((1 + math.sqrt(2)) * k * (1 / jl + 1 / (i * i * jm)))
    return fw, bw


def freq_audit():
    from scipy.optimize import brentq

    maxerr = 0.0
    rooterr = 0.0
    evaluations = 0
    results = []
    for i in GEARS:
        for alpha in ALPHAS:
            jm = JL / alpha**2
            _, a, b = plant(i, jm)
            zero, pole = poles(i, jm)
            fw, bw = crossing(i, jm)
            dc = i * i / (i * i * jm + JL)

            def real_error(w, index, target, a=a, b=b):
                return abs(native_transfer(a, b, w)[index]) / target - Q3

            root_fw = brentq(real_error, zero * 0.01, zero * (1 - 1e-10), args=(0, dc), xtol=1e-10)
            root_bw = brentq(real_error, pole * (1 + 1e-5), pole * 5, args=(1, dc / i), xtol=1e-10)
            rooterr = max(rooterr, abs(root_fw - fw), abs(root_bw - bw))
            grid = np.unique(
                np.array(
                    [
                        0.01 * zero,
                        0.1 * zero,
                        0.5 * zero,
                        fw,
                        0.95 * zero,
                        zero,
                        0.99 * pole,
                        1.01 * pole,
                        1.2 * pole,
                        bw,
                        2 * pole,
                        4 * pole,
                    ]
                )
            )
            peak = 0.0
            for w in grid:
                v = native_transfer(a, b, w)
                ref = formula(i, jm, w)
                other = np.array(
                    [
                        (1j * w) ** 2 * independent_state(i, jm, w, um, ud)[0]
                        for um, ud in ((1.0, 0.0), (0.0, 1.0))
                    ]
                )
                err = float(np.max(np.abs(v - ref) / np.maximum(1.0, np.abs(ref))))
                peer = float(np.max(np.abs(v - other) / np.maximum(1.0, np.abs(other))))
                maxerr = max(maxerr, err, peer)
                evaluations += 2
                peak = max(peak, abs(v[1]) / (dc / i))
            if bw <= pole or fw >= zero:
                raise ValueError("source crossing interpretation differs")
            results.append(
                dict(
                    gear_ratio=i,
                    alpha=alpha,
                    conditional_JM_kg_m2=jm,
                    forward_first_down_cross_rad_s=fw,
                    backward_high_side_down_cross_rad_s=bw,
                    antiresonance_rad_s=zero,
                    undamped_pole_rad_s=pole,
                    absolute_backward_dc_gain_rad_s2_per_Nm=dc / i,
                    sampled_near_pole_backward_normalized_peak=float(peak),
                )
            )
    if maxerr > 1e-6 or rooterr > 1e-5:
        raise ValueError("Wolfrom native harmonic reference differs")
    return results, maxerr, rooterr, evaluations


def rk4(rhs, x, t, h, w):
    # Continuous sinusoidal load excitation, not a controller or sampled ZOH.
    k1 = rhs(x, 0.0, math.cos(w * t))
    k2 = rhs(x + h * k1 / 2, 0.0, math.cos(w * (t + h / 2)))
    k3 = rhs(x + h * k2 / 2, 0.0, math.cos(w * (t + h / 2)))
    k4 = rhs(x + h * k3, 0.0, math.cos(w * (t + h)))
    return x + h * (k1 + 2 * k2 + 2 * k3 + k4) / 6


def time_audit():
    out = []
    n = 0
    for i in GEARS:
        jm = JL / i**2
        rhs, _, _ = plant(i, jm)
        _, pole = poles(i, jm)
        _, bw = crossing(i, jm)
        for w in (0.5 * pole, bw):
            ph = independent_state(i, jm, w, 0.0, 1.0)
            x = ph.real.copy()
            h = 2 * math.pi / w / 256
            err = 0.0
            nstep = 256 * 4
            for k in range(nstep):
                t = k * h
                want = ((1j * w) ** 2 * ph[0] * np.exp(1j * w * t)).real
                got = rhs(x, 0.0, math.cos(w * t))[1]
                err = max(err, abs(got - want))
                x = rk4(rhs, x, t, h, w)
            norm = abs((1j * w) ** 2 * ph[0])
            rel = float(err / norm)
            if rel > 1e-5:
                raise ValueError("Wolfrom native sinusoidal experiment differs")
            n += nstep
            out.append(
                dict(
                    gear_ratio=i,
                    alpha=i,
                    speed_frequency_rad_s=w,
                    ref_motor_acceleration_amplitude_rad_s2=float(norm),
                    relative_peak_error=rel,
                    ticks=nstep,
                )
            )
    return out, n


def damping_audit():
    # Independent synthetic shaft damping at fixed source-figure parameters.
    # Not estimated damping for the Wolfrom device.
    jm = JL / 222**2
    zero, pole = poles(222, jm)
    _, bw = crossing(222, jm)
    dc = 222 / (222**2 * jm + JL)
    mu = (222**2 * jm) * JL / (222**2 * jm + JL)
    rows = []
    for zeta in (0.02, 0.2, 0.7):
        c = 2 * zeta * math.sqrt(K * mu)
        _, a, b = plant(222, jm, c=c)
        peer = independent_state(222, jm, pole, 0.0, 1.0, c=c)
        val = native_transfer(a, b, pole)[1]
        diff = abs(val - (1j * pole) ** 2 * peer[0])
        if diff > 1e-8 * max(1.0, abs(val)):
            raise ValueError("damped native and independent state differ")
        rows.append(
            dict(
                conditional_damping_ratio=zeta,
                shaft_damping_Nms=c,
                normalized_response_at_undamped_pole=float(abs(val) / dc),
                normalized_response_at_lossless_bw=float(abs(native_transfer(a, b, bw)[1]) / dc),
            )
        )
    return rows


def run():
    native_path = Path(inspect.getsourcefile(joint_rhs))
    if sha(native_path.read_bytes()) != JOINT_RHS_SOURCE_SHA:
        raise ValueError("reviewed native joint RHS source differs")
    results, err, rooterr, evaluations = freq_audit()
    scenarios, ticks = time_audit()
    damping = damping_audit()
    reject = False
    try:
        formula(222, JL / 222**2, poles(222, JL / 222**2)[1])
    except ValueError:
        reject = True
    if not reject:
        raise ValueError("lossless singular resonance not rejected")
    # Same reflected total as source Table2, explicit unknown inertia split.
    total = 1.2445
    split = []
    for frac in (0.01, 0.1, 0.5, 0.9, 0.99):
        jl = total * frac
        jm = total * (1 - frac) / 222**2
        fw, bw = crossing(222, jm, jl=jl)
        split.append(
            dict(
                load_fraction=frac,
                load_inertia_kg_m2=jl,
                motor_inertia_kg_m2=jm,
                conditional_backward_bw_rad_s=bw,
                conditional_forward_bw_rad_s=fw,
            )
        )
    # Independent high-ratio limit at fixed inertias: relative high-side bandwidth
    # stays positive while raw motor-side acceleration sensitivity tends to zero.
    j = 1e-4
    high = []
    for gear in (50, 100, 222, 1000, 10000):
        _, bw = crossing(gear, j)
        high.append(
            dict(
                gear_ratio=gear,
                backward_high_side_rad_s=bw,
                backward_dc_gain=gear / (gear * gear * j + JL),
            )
        )
    return dict(
        paper_doi=DOI,
        source_pdf_url=PDF,
        source_pdf_sha256=PDF_SHA,
        source_pages=12,
        native_joint_rhs_code_sha256=JOINT_RHS_SOURCE_SHA,
        source_figure3_gear_ratios=list(GEARS),
        source_figure3_K_Nm_per_rad=K,
        source_figure3_JL_kg_m2=JL,
        source_figure3_y_axes_dimensionless_no_numeric_ticks=True,
        conditional_alpha_grid=list(ALPHAS),
        native_frequency_input_evaluations=evaluations,
        native_frequency_relative_reference_max=err,
        native_crossing_max_rad_s=rooterr,
        native_time_domain_ticks=ticks,
        time_domain_cases=scenarios,
        frequency_cases=results,
        undamped_singular_resonance_rejected=True,
        damped_conditional_cases=damping,
        source_table2_reflected_total_inertia_kg_m2=total,
        source_table2_actual_individual_inertias_confirmed=False,
        synthetic_same_total_inertia_split=split,
        synthetic_fixed_inertia_high_ratio=high,
        actual_source_measurement_rows=0,
        source_observer_rerun=False,
        source_dynamic_hardware_rerun=False,
        full_paper_acceptance=False,
        hardware_acceptance=False,
        safety_certification_claim=False,
    )


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source-pdf", required=True, type=Path)
    p.add_argument("--out", required=True, type=Path)
    p.add_argument("--verify-only", action="store_true")
    a = p.parse_args(argv)
    source(a.source_pdf)
    raw = canonical(run())
    if a.verify_only:
        if a.out.read_bytes() != raw:
            raise ValueError("Wolfrom aggregate replay differs")
    else:
        with a.out.open("xb") as f:
            f.write(raw)
    print(sha(raw))


if __name__ == "__main__":
    main()

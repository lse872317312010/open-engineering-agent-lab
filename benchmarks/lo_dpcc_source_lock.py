"""LO-DPCC exact-source, sign/port and reachable-step algebra audit."""

# ruff: noqa: E501
import argparse
import cmath
import hashlib
import json
import math
import subprocess
from pathlib import Path

import numpy as np

from benchmarks import frontier_delay_audit as old
from oeal.ir import document_hash
from oeal.models.pmsm import PMSMInput, PMSMState, electromagnetic_torque, state_derivative

ROOT = Path(__file__).resolve().parents[1]
DOI = "10.2528/pierb26011701"
PDF_URL = "https://www.jpier.org/ac_api/download.php?id=26011701"
PDF_SHA = "e5cd523b3fa97a76024b9f8a9e21184149df55f17adba8032e502f9ae9c58536"
PDF_BYTES = 5830391
TEXT_SHA = "dacc9e480878a305c14707d42e09e088674064e964d92ce73332f0ec6e3d4772"
TEXT_BYTES = 75038
PINS = {
    "benchmarks/frontier_delay_audit.py": "309644694cb3b93d4db2cfa4f0e5b48ac1b521fb379ffe4ab11cf641bc2a4f95",
    "research/paper-intake/frontier_delay/lo.md": "73fee00fb58e84da847bfa49826cf095079ebca317c9febad3a2454651e817e0",
    "src/oeal/models/pmsm.py": "494ca5dd0bfeb062340ed3f2d67f814ad6afdd3f65e3fa44fcf35eb05e0e404f",
    "src/oeal/multiphysics.py": "093bd7a0374a262343661903f5908a4833d64a8906ba0d7c24ae35df684cbcae",
    "src/oeal/algorithm_model.py": "4b626f9d96cc4f3763f6da2e11defc82e1c9fd8143d8a8885c1410b8c85d5984",
    "src/oeal/paper_source.py": "811d0f1593726687daa9f559574795ba95f64f44ab8a6fd6c6318df3b4c4b078",
    "src/oeal/ir.py": "cd48428285886634162285207235cc74f1ee97beb807a164664359f28302f54b",
    "src/oeal/models/__init__.py": "e2b59295bde93e12b922876d581058f3fa578d72234d1a7ee72aa74938fbe57d",
}
R, L, PSI, P, J, T, VDC = 1.02, 0.00059, 0.0083, 4, 1.85e-5, 0.0001, 24.0
ZO, LAMBDA = math.exp(-math.tau * 500 * T), math.exp(-math.tau * 125 * T)
B = T / L
SPEEDS = (0, 800, 3000)
SIGNS = ("literal_eq3", "physical_oeal")
MODEL = old.MOTORS["lo"]


def sha(x):
    return hashlib.sha256(x).hexdigest()


def encode(x):
    return (json.dumps(x, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()


def source(pdf):
    p = Path(pdf).absolute()
    if p.resolve() != p or not p.is_file() or p.stat().st_size != PDF_BYTES:
        raise ValueError("exact unlinked publisher PDF required")
    raw = p.read_bytes()
    if sha(raw) != PDF_SHA:
        raise ValueError("source PDF digest differs")
    text = subprocess.run(
        ["pdftotext", "-raw", "-enc", "UTF-8", "-", "-"],
        input=raw,
        capture_output=True,
        check=True,
        timeout=30,
    ).stdout
    if len(text) != TEXT_BYTES or sha(text) != TEXT_SHA:
        raise ValueError("source extraction identity differs")
    pages = text.decode().split("\f")
    if len([x for x in pages if x.strip()]) != 19:
        raise ValueError("source page count differs")
    checks = {
        2: ("ud=Rsid−ωeLqiq+Lddiddt", "uq=Rsiq+ωeψf+Lqdiqdt−ωeLdid", "Te=32pψfiq(3)"),
        3: ("Ad(ωe)=I+A(ωe)Ts", "Bd=BTs"),
        4: (
            "x̂k|k=x̂k|k−1+Lkyk−Cx̂k|k−1",
            "x̂k+1|k=Akx̂k|k+Buk−1(5b)",
            "A(k)−L(k)C=zoI2",
            "L(k)=A(k)−zoI2(6)",
            "Φa(ωe)=I+A(ωe)Ts",
            "Γa=BTs,(8)",
            "uk−1appliedduringtheinterval(k−1)→k",
        ),
        5: ("Ad(ωe)=Φa(ωe)", "Bd=Γa(9)"),
        7: (
            "i(k+2)=Ai(k+1)+Bu(k)+d(k+1)(22)",
            "i∗(k+2)−Aî(k+1|k)",
            "ê(k+1|k)=i∗(k+1)−î(k+1|k)",
            "ê(k+2|k)=i∗(k+2)−î(k+2|k)(26)",
        ),
        8: (
            "i(k+1)=Ai(k)+Bu(k−1)+d(k)(28)",
            "λd=λq=exp(−2πfbwTs)(31)",
            "i∗(k+2)−Λê(k+1|k)−Aî(k+1|k)",
            "(32)",
        ),
        11: (
            "Back-EMFconstantKe4.3Vrms/krpm",
            "DCbusvoltageVdc24V",
            "RatedtorqueTrated0.20N·m",
            "Polepairsp4",
            "Ratedspeednrated3000r·min−1",
            "RatedcurrentIrated4A",
            "SamplingperiodTs100µs",
            "StatorresistanceRs1.02Ω",
            "ObserverbandwidthfLO500Hz",
            "d-axisinductanceLd0.59mH",
            "Current-loopbandwidthfi125Hz",
            "q-axisinductanceLq0.59mH",
            "PMfluxlinkageψf0.0083Wb",
        ),
    }
    for page, tokens in checks.items():
        compact = "".join(pages[page - 1].split())
        if not all(t in compact for t in tokens):
            raise ValueError(f"source page {page} differs")
    for name, digest in PINS.items():
        p = ROOT / name
        if p.resolve() != p or sha(p.read_bytes()) != digest:
            raise ValueError("reviewed runtime differs")
    if MODEL != old.MotorParameters(R, L, L, PSI, P, J) or old.H["lo"] != T:
        raise ValueError("prior source model differs")
    return dict(
        pdf_sha256=PDF_SHA,
        pdf_bytes=PDF_BYTES,
        text_sha256=TEXT_SHA,
        text_bytes=TEXT_BYTES,
        pages=19,
        checked_pdf_pages=sorted(checks),
        rights="Publisher free-to-read; specific CC license unknown; no raw redistribution",
    )


def omega(rpm):
    if type(rpm) is not int or rpm not in SPEEDS:
        raise ValueError("unreviewed speed point")
    return P * math.tau * rpm / 60


def matrix(rpm, sign):
    w = omega(rpm)
    if sign not in SIGNS:
        raise ValueError("unreviewed cross-sign")
    a, b = 1 - R * T / L, w * T
    return np.array([[a, b], [b if sign == SIGNS[0] else -b, a]])


def observer(rpm, sign):
    a = matrix(rpm, sign)
    eye = np.eye(2)
    g = a - ZO * eye
    m = a @ (eye - g)
    aa, bb, cc, dd = a.flatten()
    det = aa * dd - bb * cc
    if det <= 0:
        raise ValueError("invalid A inverse")
    inv = np.array([[dd, -bb], [-cc, aa]]) / det
    corrected = eye - ZO * inv
    corrected_map = a @ (eye - corrected)
    root = cmath.sqrt(complex(bb * cc))
    ev = (aa + root, aa - root)
    radius = max(abs((1 + ZO) * x - x * x) for x in ev)
    e = max(
        float(np.max(abs(m - ((1 + ZO) * a - a @ a)))),
        abs(float(max(abs(np.linalg.eigvals(m)))) - radius),
        float(np.max(abs(corrected_map - ZO * eye))),
        float(np.max(abs(a - g - ZO * eye))),
    )
    if e > 1e-12:
        raise ValueError("independent observer map differs")
    return (
        a,
        g,
        corrected,
        dict(
            rpm=rpm,
            sign=sign,
            matrix_A=a.tolist(),
            printed_gain=g.tolist(),
            literal_error_map=m.tolist(),
            corrected_gain=corrected.tolist(),
            corrected_error_map=corrected_map.tolist(),
            literal_spectral_radius=radius,
            literal_departure_from_zoI=float(np.max(abs(m - ZO * eye))),
            independent_map_residual=e,
        ),
    )


def voltage(rpm, d, q, sign):
    w = omega(rpm)
    if sign not in SIGNS:
        raise ValueError("unreviewed cross-sign")
    return complex(R * d - w * L * q, R * q + w * PSI + (-1 if sign == SIGNS[0] else 1) * w * L * d)


def exact_hold(rpm, x, v):
    alpha = complex(-R / L, -omega(rpm))
    e = cmath.exp(alpha * T)
    return e * x + (v - complex(0, omega(rpm) * PSI)) / L * (e - 1) / alpha


def power_cases():
    rows = []
    for rpm in SPEEDS:
        w = omega(rpm)
        for d, q in ((1.0, 2.0), (-1.0, 2.0), (0.0, 2.0), (1.0, 0.0)):
            x = complex(d, q)
            st = PMSMState(d, q, w / P)
            te = electromagnetic_torque(st, MODEL)
            for sign in SIGNS:
                v = voltage(rpm, d, q, sign)
                if abs(v) > VDC / math.sqrt(3):
                    raise ValueError("isolated held port outside ideal SVM")
                p = 1.5 * (v.real * d + v.imag * q)
                pr = 1.5 * R * (d * d + q * q)
                pm = te * w / P
                literal_balance = p - pr - pm
                target = -3 * w * L * d * q if sign == SIGNS[0] else 0.0
                dy = state_derivative(st, PMSMInput(v.real, v.imag), MODEL)
                dw = 1.5 * L * (d * dy.id_a + q * dy.iq_a)
                balance = p - pr - pm - dw
                y = old.native("lo", w, x, v, hold="dq", parts=8)
                ref = exact_hold(rpm, x, v)
                target_q = -2 * w * d if sign == SIGNS[0] else 0.0
                if (
                    max(
                        abs(literal_balance - target),
                        abs(balance),
                        abs(dy.id_a),
                        abs(dy.iq_a - target_q),
                    )
                    > 1e-9
                    or abs(y - ref) > 2e-8
                ):
                    raise ValueError("independent physical port witness differs")
                rows.append(
                    dict(
                        rpm=rpm,
                        sign=sign,
                        initial_dq_A=[d, q],
                        voltage_dq_V=[v.real, v.imag],
                        requested_voltage_peak_V=abs(v),
                        conditional_ideal_svm_feasible=True,
                        claimed_steady_energy_residual_W=literal_balance,
                        independent_expected_residual_W=target,
                        actual_native_energy_residual_W=balance,
                        native_current_derivative_A_s=[dy.id_a, dy.iq_a],
                        native_endpoint_change_A=[(y - x).real, (y - x).imag],
                        native_independent_endpoint_error_A=abs(y - ref),
                    )
                )
    return rows


def step_cases():
    compiled = old.model("lo-delay")
    rows = []
    for rpm in SPEEDS:
        w = omega(rpm)
        for sign in SIGNS:
            a, g0, g1, row = observer(rpm, sign)
            cases = []
            # Synthetic static sample pair, queued net voltage and held reference.
            y = np.array([0.4, 1.1])
            p = np.array([0.3, 0.9])
            u = np.array([1.1, 1.7])
            r = np.array([0.6, 1.3])
            x1 = a @ y + B * u
            for gain, g in (("printed_eq6_as_correction", g0), ("candidate_inverse_map", g1)):
                for pole in (0.0, LAMBDA):
                    vals = dict(
                        yd=y[0],
                        yq=y[1],
                        rd=r[0],
                        rq=r[1],
                        ud=u[0],
                        uq=u[1],
                        b=B,
                        add=a[0, 0],
                        adq=a[0, 1],
                        aqd=a[1, 0],
                        aqq=a[1, 1],
                        gdd=g[0, 0],
                        gdq=g[0, 1],
                        gqd=g[1, 0],
                        gqq=g[1, 1],
                        pole=pole,
                    )
                    vals = {k: float(v) for k, v in vals.items()}
                    out = old.checked_step(
                        "lo-delay", compiled, vals, dict(pd=float(p[0]), pq=float(p[1]))
                    )
                    o = out["outputs"]
                    n = np.array([o["nd"], o["nq"]])
                    v = np.array([o["vd"], o["vq"]])
                    cd = float(p[0] + g[0, 0] * (y[0] - p[0]) + g[0, 1] * (y[1] - p[1]))
                    cq = float(p[1] + g[1, 0] * (y[0] - p[0]) + g[1, 1] * (y[1] - p[1]))
                    nd = a[0, 0] * cd + a[0, 1] * cq + B * u[0]
                    nq = a[1, 0] * cd + a[1, 1] * cq + B * u[1]
                    vn = np.array(
                        [
                            (r[0] - pole * (r[0] - nd) - a[0, 0] * nd - a[0, 1] * nq) / B,
                            (r[1] - pole * (r[1] - nq) - a[1, 0] * nd - a[1, 1] * nq) / B,
                        ]
                    )
                    m = a @ (np.eye(2) - g)
                    estimated_error = r - (a @ n + B * v) - pole * (r - n)
                    true_error = r - (a @ x1 + B * v) - (pole * (r - n) - a @ (x1 - n))
                    err = max(
                        abs(o["cd"] - cd),
                        abs(o["cq"] - cq),
                        abs(n[0] - nd),
                        abs(n[1] - nq),
                        float(np.max(abs(v - vn))),
                        float(np.max(abs(x1 - n - m @ (y - p)))),
                        float(np.max(abs(estimated_error))),
                        float(np.max(abs(true_error))),
                        abs(out["state"]["pd"] - n[0]),
                        abs(out["state"]["pq"] - n[1]),
                    )
                    # Source Eq28 command epoch and terminal/net alternative.
                    wrong = a @ y + B * v
                    term = v + np.array([0.0, w * PSI])
                    mixed = a @ n + B * term
                    # Oracle-known future r2 at a hypothetical 1 kHz reference edge:
                    # compound model takes same current reference for both epochs,
                    # whereas printed Eq26/32 permit distinct r1 and r2.
                    r1 = r - np.array([0.0, 0.2])
                    generalized = (r - pole * (r1 - n) - a @ n) / B
                    target_residual = r - (a @ n + B * generalized) - pole * (r1 - n)
                    held_difference = r - (a @ n + B * v) - pole * (r1 - n)
                    if (
                        max(
                            err,
                            float(np.max(abs(wrong - x1 - B * (v - u)))),
                            abs((mixed - (a @ n + B * v))[1] - B * w * PSI),
                            float(np.max(abs(target_residual))),
                            float(np.max(abs(held_difference - pole * (r - r1)))),
                        )
                        > 1e-12
                    ):
                        raise ValueError("compiled source/timing identity differs")
                    cases.append(
                        dict(
                            gain=gain,
                            pole=float(pole),
                            prediction_dq_A=n.tolist(),
                            new_net_voltage_dq_V=v.tolist(),
                            conditional_terminal_voltage_dq_V=term.tolist(),
                            conditional_terminal_in_ideal_svm=bool(
                                np.linalg.norm(term) <= VDC / math.sqrt(3)
                            ),
                            prediction_error_A=(x1 - n).tolist(),
                            wrong_immediate_command_error_A=float(np.linalg.norm(wrong - x1)),
                            terminal_in_net_model_error_A=float(
                                np.linalg.norm(mixed - (a @ n + B * v))
                            ),
                            hypothetical_oracle_reference_q_edge_A=0.2,
                            held_reference_boundary_error_A=float(np.linalg.norm(held_difference)),
                            two_reference_voltage_difference_V=float(
                                np.linalg.norm(generalized - v)
                            ),
                            independent_max_abs=err,
                        )
                    )
            row["compiled_cases"] = cases
            rows.append(row)
    return rows, document_hash(compiled.description)


def rating():
    kt = 1.5 * P * PSI
    phase = PSI * P * math.tau * 1000 / 60
    rows = []
    # Table4 4A rated and Ke 4.3Vrms/krpm do not specify conventions.
    for label, q in (
        ("4A_as_peak_amplitude", 4.0),
        ("4A_as_RMS_then_peak", 4 * math.sqrt(2)),
        ("0.20Nm_eq17", 0.20 / kt),
    ):
        for rpm in (800, 3000):
            v = voltage(rpm, 0.0, q, SIGNS[1])
            rows.append(
                dict(
                    convention=label,
                    rpm=rpm,
                    iq_peak_A=q,
                    torque_Nm=kt * q,
                    voltage_peak_V=abs(v),
                    ideal_svm_limit_V=VDC / math.sqrt(3),
                    feasible=abs(v) <= VDC / math.sqrt(3),
                )
            )
    return dict(
        source_current_A=4.0,
        source_current_peak_or_rms_known=False,
        source_Ke_Vrms_per_krpm=4.3,
        source_Ke_line_vs_phase_known=False,
        conditional_phase_rms_Ke=phase / math.sqrt(2),
        conditional_line_rms_Ke=phase * math.sqrt(3 / 2),
        source_joint_rated_point_verified=False,
        conditional_cases=rows,
    )


def run(pdf):
    src = source(pdf)
    steps, model_sha = step_cases()
    power = power_cases()
    return dict(
        schema="oeal.lo-dpcc-source-lock/1",
        doi=DOI,
        source=src,
        benchmark_sha256=sha(Path(__file__).read_bytes()),
        runtime_pins=PINS,
        prior_compiled_model_description_sha256=model_sha,
        source_parameters=dict(
            R_ohm=R,
            L_H=L,
            psi_Wb=PSI,
            pole_pairs=P,
            inertia_kgm2=J,
            current_period_s=T,
            Vdc_V=VDC,
            observer_bandwidth_Hz=500,
            current_loop_bandwidth_Hz=125,
        ),
        source_printed_eq3_both_cross_voltage_signs_negative=True,
        source_author_actual_cross_sign_known=False,
        source_author_actual_observer_gain_known=False,
        source_zo=ZO,
        source_lambda=LAMBDA,
        source_eq5b_prose_previous_vs_eq28_next_interval_conflict=True,
        source_actual_reference_boundary_known=False,
        observer_and_reachable_step=steps,
        isolated_native_power_port=power,
        actual_native_holds=len(power),
        native_substeps=8 * len(power),
        conditional_rating=rating(),
        source_raw_samples_available=False,
        old_dynamic_trajectories_rerun=False,
        scientific_acceptance=False,
        hardware_acceptance=False,
    )


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--pdf", required=True, type=Path)
    p.add_argument("--out", required=True, type=Path)
    p.add_argument("--verify-only", action="store_true")
    a = p.parse_args()
    out = a.out.absolute()
    if (
        out.parent.resolve() != out.parent
        or out.is_symlink()
        or (not a.verify_only and out.exists())
    ):
        raise ValueError("fresh unlinked output required")
    data = encode(run(a.pdf))
    if a.verify_only:
        if not out.is_file() or out.stat().st_size != len(data) or out.read_bytes() != data:
            raise ValueError("exact replay differs")
    else:
        with out.open("xb") as f:
            f.write(data)


if __name__ == "__main__":
    main()

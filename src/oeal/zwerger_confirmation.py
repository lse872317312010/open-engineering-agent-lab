"""Conditional Zwerger reduced nonlinear body-EKF recurrence confirmation."""

import hashlib
import math
from fractions import Fraction
from pathlib import Path

import numpy as np

from oeal.algorithm_model import compile_model
from oeal.ir import document_hash
from oeal.paper_pipeline import generate_algorithm, run_generated

PROFILE = "zwerger-body-d-full-tuned-conditional-recurrence"
MODEL = "8d99dfd0d9bf09f9983516935e8bb0044942dbefdfa59ced8c6363d7a769d625"
MANIFEST = "3110454a7b65545c2de12a536b1718c44b35a37c469ab4e4e0f16d2c847c00de"
SOURCE = "344592934a83bc8d918226efe6926348c2953889bee620f3bbeeb40c5e303727"
PDF = "43f2043edd49095e97a75ddccaa68fbdbb6175c2348c3544040a87ce2ed8ebb6"
REVIEWED_INPUT_SEQUENCE = "3126c7564e1df650a979e140201b648e8eeecf4b92bf7911c8820c665aea3190"
PERIOD = 0.0001


def _transpose(a):
    return list(map(list, zip(*a, strict=True)))


def _mul(a, b):
    return [
        [sum(x * y for x, y in zip(row, col, strict=True)) for col in _transpose(b)] for row in a
    ]


def _positive_inductances(*values):
    if not all(math.isfinite(float(v)) and v > 0 for v in values):
        raise ValueError("nonfinite or nonpositive old/predicted/posterior inductance")


def _rational_reference(sample, state, parameters):
    """Exact local body equations, matrix products and Joseph covariance update."""
    par = {k: Fraction(v["value"]) for k, v in parameters.items()}
    old = {k: Fraction(v) for k, v in state.items()}
    sample = {k: Fraction(v) for k, v in sample.items()}
    i, L = old["i"], old["L"]
    if L <= 0 or old["p"] <= 0 or old["p"] * old["r"] - old["s"] ** 2 <= 0:
        raise ValueError("invalid EKF covariance/inductance domain")
    a, b, c, lam, T = (par[k] for k in ("a", "b", "c", "lam", "T"))
    v = sample["v"]
    rate = lam * i + v / L
    ip = i + T * rate
    g = c + i * (2 * b + 3 * a * i)
    gp = 2 * b + 6 * a * i
    Lp = L + T * g * rate
    # Independent derivative of body discrete map. Appendix listing uses ip.
    f = 1 + T * lam
    j = -T * v / L**2
    u = T * (gp * rate + g * lam)
    z = 1 + g * j
    J = [[f, j], [u, z]]
    P = [[old["p"], old["s"]], [old["s"], old["r"]]]
    pm = _mul(_mul(J, P), _transpose(J))
    pm[0][0] += par["Qi"]
    pm[1][1] += par["Ql"]
    ki = pm[0][0] / (pm[0][0] + par["Ri"])
    kl = pm[1][0] / (pm[0][0] + par["Ri"])
    posterior = [ip + ki * (sample["meas"] - ip), Lp + kl * (sample["meas"] - ip)]
    _positive_inductances(L, Lp, posterior[1])
    # Joseph form not compiler's direct (I-KH) P^- representation.
    m = [[1 - ki, Fraction(0)], [-kl, Fraction(1)]]
    pc = _mul(_mul(m, pm), _transpose(m))
    gain = [ki, kl]
    pc = [[pc[x][y] + par["Ri"] * gain[x] * gain[y] for y in range(2)] for x in range(2)]
    if pc[0][0] <= 0 or pc[0][0] * pc[1][1] - pc[0][1] ** 2 <= 0:
        raise ValueError("nonpositive exact posterior covariance")
    # The listing names ip 'didt'; a dimensioned 1/s numerical multiplier
    # exposes the mismatch without endorsing the source author implementation.
    listing_L = L + T * g * ip * par["num"]
    return dict(
        rate=rate,
        ip=ip,
        f=f,
        j=j,
        g=g,
        gp=gp,
        Lp=Lp,
        u=u,
        z=z,
        pp=pm[0][0],
        ss=pm[0][1],
        rr=pm[1][1],
        ki=ki,
        kl=kl,
        nexti=posterior[0],
        nextL=posterior[1],
        nextp=pc[0][0],
        nexts=pc[0][1],
        nextr=pc[1][1],
    ), abs(float(listing_L - Lp))


def _fixture(k):
    i = -float((k * 17) % 150)
    L = 0.0002 + (k % 5) * 0.000025
    p = 0.1 + (k % 7) * 0.03
    r = (1 + k % 4) * 1e-9
    s = (k % 3 - 1) * 0.3 * math.sqrt(p * r)
    return dict(meas=i + (k % 5 - 2) * 0.3, v=(k % 9 - 4) * 0.2, q0=10.0, q1=10.2), dict(
        i=i, L=L, p=p, s=s, r=r
    )


def _error(actual, expected):
    e = abs(actual - float(expected)) / max(1e-12, abs(float(expected)))
    if not math.isfinite(e) or e > 1e-7:
        raise ValueError("Zwerger nonlinear recurrence reference mismatch")
    return float(e)


def _numeric_reference(sample, old, par):
    i, L = old["i"], old["L"]
    a, b, c, lam, T = (par[k]["value"] for k in ("a", "b", "c", "lam", "T"))
    rate = lam * i + sample["v"] / L
    ip = i + T * rate
    g = (3 * a * i + 2 * b) * i + c
    pred = np.array([ip, L + T * g * rate])
    J = np.array(
        [
            [1 + T * lam, -T * sample["v"] / L**2],
            [T * ((6 * a * i + 2 * b) * rate + g * lam), 1 - T * g * sample["v"] / L**2],
        ]
    )
    oldP = np.array([[old["p"], old["s"]], [old["s"], old["r"]]])
    cov = J @ oldP @ J.T + np.diag([par["Qi"]["value"], par["Ql"]["value"]])
    rv = par["Ri"]["value"]
    K = cov[:, 0] / (cov[0, 0] + rv)
    x = pred + K * (sample["meas"] - pred[0])
    M = np.eye(2) - np.outer(K, [1.0, 0.0])
    posterior = M @ cov @ M.T + rv * np.outer(K, K)
    return x, posterior, pred, J


def confirm(document, source, sequence):
    if (
        document_hash(document) != MODEL
        or document_hash(source) != MANIFEST
        or source["source_sha256"] != SOURCE
        or document_hash(generate_algorithm(document["specification"], source)) != MODEL
    ):
        raise ValueError("wrong Zwerger reviewed model/source")
    if document_hash(sequence) != REVIEWED_INPUT_SEQUENCE:
        raise ValueError("wrong exact reviewed Zwerger native input sequence")
    spec = document["specification"]
    if spec["period_s"] != PERIOD or len(spec["equations"]) != 19 or len(spec["states"]) != 5:
        raise ValueError("Zwerger model dimensions differ")
    p = spec["parameters"]
    model = compile_model(spec, source)
    max_exact = wrong_listing = 0.0
    witnesses = []
    for k in range(24):
        sample, state = _fixture(k)
        actual = model.step(sample, state)
        ref, wrong = _rational_reference(sample, state, p)
        _positive_inductances(state["L"], actual["signals"]["Lp"], actual["state"]["L"])
        if set(actual["signals"]) != set(ref):
            raise ValueError("Zwerger exact intermediate terms differ")
        max_exact = max(max_exact, *(_error(actual["signals"][n], v) for n, v in ref.items()))
        wrong_listing = max(wrong_listing, wrong)
        witness = sample | state
        for n, v in ref.items():
            witness[n], witness["reference_" + n] = actual["signals"][n], float(v)
        witnesses.append(witness)
    columns, rows, receipt = run_generated(document, source, sequence)
    if len(rows) != 200:
        raise ValueError("Zwerger reviewed 200-host-sample scope required")
    old = model.initial_state
    e_i = e_L = e_p = e_j = 0.0
    min_eig = math.inf
    min_L = math.inf
    for k, (sample, row) in enumerate(zip(sequence["inputs"], rows, strict=True)):
        obs = dict(zip(columns, row, strict=True))
        if obs["tick"] != k or obs["time_s"] != k * PERIOD:
            raise ValueError("Zwerger clock differs")
        _positive_inductances(
            old["L"],
            obs["state_before.L"],
            obs["output.Lp"],
            obs["output.nextL"],
            obs["state_after.L"],
        )
        x, P, pred, J = _numeric_reference(sample, old, p)
        _positive_inductances(pred[1], x[1])
        min_L = min(
            min_L,
            obs["state_before.L"],
            obs["output.Lp"],
            obs["output.nextL"],
            obs["state_after.L"],
        )
        e_i = max(e_i, abs(obs["output.nexti"] - x[0]), abs(obs["output.ip"] - pred[0]))
        e_L = max(e_L, abs(obs["output.nextL"] - x[1]), abs(obs["output.Lp"] - pred[1]))
        compP = np.array(
            [
                [obs["state_after.p"], obs["state_after.s"]],
                [obs["state_after.s"], obs["state_after.r"]],
            ]
        )
        e_p = max(e_p, float(np.linalg.norm(compP - P) / max(1e-12, np.linalg.norm(P))))
        e_j = max(
            e_j,
            float(
                np.max(
                    abs(
                        J
                        - np.array(
                            [
                                [obs["equation.f"], obs["equation.j"]],
                                [obs["equation.u"], obs["equation.z"]],
                            ]
                        )
                    )
                )
            ),
        )
        min_eig = min(min_eig, float(np.linalg.eigvalsh(compP)[0]))
        old = dict(
            i=float(x[0]), L=float(x[1]), p=float(P[0, 0]), s=float(P[0, 1]), r=float(P[1, 1])
        )
    if (
        e_i > 1e-7
        or e_L > 1e-10
        or e_p > 1e-7
        or e_j > 1e-6
        or min_eig <= 0
        or wrong_listing < 1e-8
    ):
        raise ValueError("Zwerger reference or named source ambiguity witness differs")
    report = dict(
        schema="oeal.algorithm-confirmation/1",
        profile=PROFILE,
        model_sha256=MODEL,
        source_manifest_sha256=MANIFEST,
        source_sha256=SOURCE,
        reviewed_pdf_sha256=PDF,
        source_kind="reviewed_transcription_not_original_pdf",
        source_pdf_reverified_by_this_profile=False,
        verifier_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        compiler_sha256=hashlib.sha256(
            Path(__file__).with_name("algorithm_model.py").read_bytes()
        ).hexdigest(),
        input_sequence_sha256=document_hash(sequence),
        model_confirmation="confirmed_scoped_recurrence",
        scope=dict(
            period_s=PERIOD,
            axis="d",
            source="body Eqs41,43,45,47–49 and covariance Eqs61–65",
            curve="approximate Fig4 digitized full cubic; not original coefficients",
            gains="tuned synthetic lambda/process covariance; not original author's listing",
            listing_rate_ambiguity="next current versus current rate; no author correction claimed",
            source_covariance_output_label_swap_retained=True,
            author_identification_confirmed=False,
            physical_input_epoch_confirmed=False,
            plant="exact reviewed native sample sequence; no physical plant admission",
        ),
        checks=dict(
            exact_rational_reference=True,
            covered_equations=19,
            arbitrary_states=len(witnesses),
            arbitrary_relative_max_error=max_exact,
            listing_same_old_state_prior_L_difference_H=wrong_listing,
            sequential_ticks=len(rows),
            state_current_max_error_A=float(e_i),
            state_inductance_max_error_H=float(e_L),
            relative_covariance_max_error=e_p,
            jacobian_max_error=e_j,
            min_covariance_eigenvalue=min_eig,
            finite_positive_old_predicted_posterior_L_all_ticks=True,
            min_inductance_H=min_L,
            lean="not_executed; rational sampled reference is not a universal theorem",
        ),
        existing_replay_receipt=receipt,
        closed_loop_admission="blocked_experimental_binding_only",
        scientific_acceptance="not_evaluated",
    )
    return report, witnesses, columns, rows

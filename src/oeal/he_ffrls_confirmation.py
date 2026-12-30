"""He Eq9 four-row nonlinear FFRLS model confirmation; not identification admission."""

import hashlib
import math
from fractions import Fraction
from pathlib import Path

import numpy as np

from oeal.algorithm_model import compile_model
from oeal.ir import document_hash
from oeal.paper_pipeline import generate_algorithm, run_generated

PROFILE = "he-ffrls-four-rows-fixed-recurrence"
MODEL = "ee97a6aa437f6e08440f8e1ae03e4d40a1718d07565aba741e0ee78b9c7c850b"
DESCRIPTION = "86692377a9136be2aff0bd3a9d2724c3529f1b27fb40d64bb070041ae24eb1f4"
MANIFEST = "c7f4d004a6b2d292633aa75a5e3c7f3b67dc7830331c0722376f22ea4a247ca9"
SOURCE = "d2a569df7e32722c7e08c3ff0e2b37c68af3898217e5a18802a9201777e46b84"
PDF = "f0116f04b08066bb0f9ff0f844ec847cb3f33cb7b68a8c79c46ee2d2f843591e"
REVIEWED_INPUT_SEQUENCE = "56d39a619fec8a4ff320fe7c2108c00f189f69907027a318f9c1643cae58b791"
PERIOD = 0.00025
SCALE = np.array([100.0, 200.0, 20.0])
PAIRS = ((0, 0), (0, 1), (0, 2), (1, 1), (1, 2), (2, 2))
N = range(3)
LAMBDA = 0.995


def _f(x):
    return Fraction(x)


def _inverse(m):
    """Exact rational pivot elimination, independent of covariance rank-one update."""
    a = [list(row) + [Fraction(int(i == j)) for j in N] for i, row in enumerate(m)]
    for j in N:
        pivot = next((i for i in range(j, 3) if a[i][j]), None)
        if pivot is None:
            raise ValueError("singular independent information matrix")
        a[j], a[pivot] = a[pivot], a[j]
        scale = a[j][j]
        a[j] = [v / scale for v in a[j]]
        for i in N:
            if i != j:
                factor = a[i][j]
                a[i] = [v - factor * w for v, w in zip(a[i], a[j], strict=True)]
    return [row[3:] for row in a]


def _matvec(m, x):
    return [sum(a * b for a, b in zip(row, x, strict=True)) for row in m]


def _p(old):
    return [[old[f"p{min(i, j)}{max(i, j)}"] for j in N] for i in N]


def _positive(m):
    # Sylvester criterion in exact arithmetic.
    return (
        m[0][0] > 0
        and m[0][0] * m[1][1] - m[0][1] ** 2 > 0
        and (
            m[0][0] * (m[1][1] * m[2][2] - m[1][2] ** 2)
            - m[0][1] * (m[0][1] * m[2][2] - m[1][2] * m[0][2])
            + m[0][2] * (m[0][1] * m[1][2] - m[1][1] * m[0][2])
        )
        > 0
    )


def _oracle(sample, old):
    """All 80 intermediates with exact rational information-matrix solve."""
    p = [[_f(v) for v in row] for row in _p(old)]
    w = [_f(old[f"w{i}"]) for i in N]
    result = {}
    wrong = 0.0
    for row in range(4):
        prefix = f"r{row}"
        a = [_f(sample[prefix + f"a{i}"]) for i in N]
        y, lam = (_f(sample[prefix + n]) for n in ("y", "lam"))
        if not 0 < lam <= 1 or not _positive(p):
            raise ValueError("invalid exact covariance or forgetting domain")
        d = [[v / lam for v in line] for line in p]
        q = _matvec(d, a)
        den = 1 + sum(x * z for x, z in zip(a, q, strict=True))
        info = _inverse(p)
        rhs = _matvec(info, w)
        j = [[lam * info[i][k] + a[i] * a[k] for k in N] for i in N]
        pnew = _inverse(j)
        wnew = _matvec(pnew, [lam * rhs[i] + a[i] * y for i in N])
        if den < 1 or not _positive(pnew):
            raise ValueError("nonpositive exact information update")
        err = y - sum(x * z for x, z in zip(a, w, strict=True))
        # Deliberate use of inflated prior instead of posterior covariance.
        wrong = max(
            wrong, max(abs(float((w[i] + q[i] * err - wnew[i]) / int(SCALE[i]))) for i in N)
        )
        result.update({prefix + f"d{i}{k}": d[i][k] for i, k in PAIRS})
        result.update({prefix + f"q{i}": q[i] for i in N})
        result[prefix + "den"] = den
        result.update({prefix + f"p{i}{k}": pnew[i][k] for i, k in PAIRS})
        result[prefix + "err"] = err
        result.update({prefix + f"w{i}": wnew[i] for i in N})
        p, w = pnew, wnew
    return result, wrong


def _compare(actual, expected):
    target = float(expected)
    error = abs(actual - target) / max(1.0, abs(target))
    if not math.isfinite(error) or error > 2e-8:
        raise ValueError("He exact information recurrence mismatch")
    return error


def _fixture(k):
    # Arbitrary SPD correlated state in scaled coordinates, not an author prior.
    lower = [
        [Fraction(2 + k % 3), 0, 0],
        [Fraction((k % 5) - 2, 4), 2, 0],
        [Fraction(1, 3), Fraction(-1, 4), 3],
    ]
    p = [
        [sum(lower[i][j] * lower[t][j] for j in N) * int(SCALE[i] * SCALE[t]) for t in N] for i in N
    ]
    old = {f"p{i}{j}": float(p[i][j]) for i, j in PAIRS}
    old.update({f"w{i}": float((k - i * 3) / 5 * SCALE[i]) for i in N})
    sample = {}
    for row in range(4):
        prefix = f"r{row}"
        for i in N:
            sample[prefix + f"a{i}"] = float(((k + row * 3 + i * 5) % 11 - 5) / (16 * SCALE[i]))
        sample[prefix + "y"] = (row - k % 5) * 0.3
        sample[prefix + "lam"] = LAMBDA if row == 0 else 1.0
    if k == 0:
        sample = {name: 1.0 if name.endswith("lam") else 0.0 for name in sample}
    return sample, old


def _validate_sample(sample):
    if set(sample) != {
        f"r{row}{name}" for row in range(4) for name in ("a0", "a1", "a2", "y", "lam")
    }:
        raise ValueError("wrong FFRLS row fields")
    if not all(
        type(v) in (int, float) and math.isfinite(v) and abs(v) <= 100 for v in sample.values()
    ):
        raise ValueError("invalid bounded FFRLS input")
    factors = [sample[f"r{row}lam"] for row in range(4)]
    if factors == [1.0] * 4:
        if any(v != 0 for n, v in sample.items() if not n.endswith("lam")):
            raise ValueError("skip must freeze all rows")
        return False
    if factors != [LAMBDA, 1.0, 1.0, 1.0]:
        raise ValueError("reviewed one-discount-per-period scope required")
    return True


def confirm(document, source, sequence):
    """Fixed generated model, rational all-intermediate proofs and actual row replay."""
    if document_hash(source) != MANIFEST or source["source_sha256"] != SOURCE:
        raise ValueError("wrong He source identity")
    if (
        document_hash(document) != MODEL
        or document_hash(document["description"]) != DESCRIPTION
        or document_hash(generate_algorithm(document["specification"], source)) != MODEL
    ):
        raise ValueError("wrong He reviewed generated model identity")
    if document_hash(sequence) != REVIEWED_INPUT_SEQUENCE:
        raise ValueError("wrong exact reviewed He native input sequence")
    spec = document["specification"]
    if spec["period_s"] != PERIOD or len(spec["equations"]) != 80 or len(spec["states"]) != 9:
        raise ValueError("wrong FFRLS model clock or state shape")
    if set(sequence) != {"inputs"} or len(sequence["inputs"]) != 96:
        raise ValueError("reviewed 96-period input scope required")
    flags = [_validate_sample(s) for s in sequence["inputs"]]
    if sum(flags) != 84:
        raise ValueError("expected 84 accepted and 12 frozen intervals")
    model = compile_model(spec, source)
    max_exact = wrong_prior = 0.0
    witnesses = []
    for k in range(20):
        sample, old = _fixture(k)
        actual = model.step(sample, old)
        ref, wrong = _oracle(sample, old)
        if set(ref) != set(actual["signals"]):
            raise ValueError("exact FFRLS intermediate inventory differs")
        error = max(_compare(actual["signals"][name], value) for name, value in ref.items())
        max_exact = max(max_exact, error)
        wrong_prior = max(wrong_prior, wrong)
        if k == 0 and actual["state"] != old:
            raise ValueError("FFRLS exact frozen skip differs")
        witness = sample | old
        for name in ref:
            witness[name], witness["reference_" + name] = actual["signals"][name], float(ref[name])
        witnesses.append(witness)
    columns, rows, receipt = run_generated(document, source, sequence)
    old = model.initial_state
    cov = np.array(_p(old)) / np.outer(SCALE, SCALE)
    info = np.linalg.inv(cov)
    w = np.array([old[f"w{i}"] for i in N]) / SCALE
    rhs = info @ w
    max_fit = max_cov = 0.0
    min_eig = math.inf
    wrong_skip = wrong_forgetting = 0.0
    for k, (sample, row, enabled) in enumerate(zip(sequence["inputs"], rows, flags, strict=True)):
        obs = dict(zip(columns, row, strict=True))
        if obs["tick"] != k or obs["time_s"] != k * PERIOD:
            raise ValueError("FFRLS time epoch differs")
        if not enabled:
            for name in old:
                if obs["state_before." + name] != obs["state_after." + name]:
                    raise ValueError("FFRLS frozen skip differs")
            wrong_skip = max(
                wrong_skip, float(np.max(abs(np.linalg.inv(info) / LAMBDA - np.linalg.inv(info))))
            )
        for r in range(4):
            pre = f"r{r}"
            a = np.array([sample[pre + f"a{i}"] for i in N]) * SCALE
            y, lam = sample[pre + "y"], sample[pre + "lam"]
            oldinfo = info.copy()
            info = lam * info + np.outer(a, a)
            rhs = lam * rhs + a * y
            expected = np.linalg.solve(info, rhs)
            rcov = np.linalg.inv(info)
            v = np.array([obs["equation." + pre + f"w{i}"] for i in N]) / SCALE
            cov = np.array(
                [[obs["equation." + pre + f"p{min(i, j)}{max(i, j)}"] for j in N] for i in N]
            ) / np.outer(SCALE, SCALE)
            max_fit = max(max_fit, float(np.max(abs(v - expected))))
            max_cov = max(
                max_cov, float(np.linalg.norm(cov - rcov) / max(1.0, np.linalg.norm(rcov)))
            )
            min_eig = min(min_eig, float(np.linalg.eigvalsh(cov)[0]))
            if enabled and r > 0:
                wrong = np.linalg.inv(LAMBDA * oldinfo + np.outer(a, a))
                wrong_forgetting = max(wrong_forgetting, float(np.linalg.norm(wrong - rcov)))
        old = {name: obs["state_after." + name] for name in old}
    if (
        max_fit > 1e-6
        or max_cov > 1e-6
        or min_eig <= 0
        or min(wrong_prior, wrong_skip, wrong_forgetting) <= 1e-6
    ):
        raise ValueError("FFRLS numeric or negative controls failed")
    report = dict(
        schema="oeal.algorithm-confirmation/1",
        profile=PROFILE,
        model_sha256=MODEL,
        source_manifest_sha256=MANIFEST,
        source_sha256=SOURCE,
        verifier_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        compiler_sha256=hashlib.sha256(
            Path(__file__).with_name("algorithm_model.py").read_bytes()
        ).hexdigest(),
        input_sequence_sha256=document_hash(sequence),
        reviewed_pdf_sha256=PDF,
        source_kind="reviewed_transcription_not_original_pdf",
        source_pdf_reverified_by_this_profile=False,
        model_confirmation="confirmed_scoped_recurrence",
        scope=dict(
            period_s=PERIOD,
            source="Eq9 scalar FFRLS; four-row schedule is fixture",
            forgetting=LAMBDA,
            normalization="three SI coordinate scales, scalar 1 A noise",
            physical_regression_confirmed=False,
            gate_firmware_confirmed=False,
            parameter_identification_confirmed=False,
            plant="exact reviewed native row sequence; no feedback or physical plant admission",
        ),
        checks=dict(
            exact_rational_reference=True,
            covered_equations=80,
            arbitrary_states=len(witnesses),
            arbitrary_max_scaled_error=max_exact,
            arbitrary_wrong_prior_gain_normalized_max=wrong_prior,
            sequential_ticks=len(rows),
            accepted_ticks=sum(flags),
            skipped_ticks=len(rows) - sum(flags),
            normalized_state_max_error=max_fit,
            relative_covariance_max_error=max_cov,
            normalized_covariance_min_eigenvalue=min_eig,
            wrong_skip_covariance_max=wrong_skip,
            wrong_per_row_forgetting_covariance_norm=wrong_forgetting,
            lean="not_executed; exact rational arithmetic not a Lean theorem",
        ),
        existing_replay_receipt=receipt,
        closed_loop_admission="blocked_experimental_binding_only",
        scientific_acceptance="not_evaluated",
    )
    return report, witnesses, columns, rows

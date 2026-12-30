"""Fixed Wang 2DOF RST unsaturated recurrence and Bezout confirmation."""

import ast
import cmath
import hashlib
import math
from fractions import Fraction
from pathlib import Path

import numpy as np

from oeal.algorithm_model import compile_model
from oeal.ir import document_hash
from oeal.paper_confirmation import _affine
from oeal.paper_pipeline import generate_algorithm, run_generated

PROFILE = "wang-rst-fixed-200hz-design2-recurrence"
MODEL = "faefd6f4bfcc8b0b17ad1ea590377190148d7c4ff4f5e7ca7c4c696de4debad9"
MANIFEST = "4028afbb56981be41d0b51d38b3af45c41a6c688bf4b8fac02a1fc865b8f984d"
SOURCE = "299724e044c8a89aa08adbde5737d8d903d652f5026b043bcd12242287f0a33a"
PDF = "97f9ca78d5d95c9e1ee64526e54309ff38692aee67ffd62f8e47462ac304e41d"
REVIEWED_INPUT_SEQUENCE = "5477509adbce66842d40167530477c51cd9929f0e29e4a4f69a58caee557c808"
PERIOD = 0.0001
P = 0.5464
TERMS = (
    ("T0", "r", 1),
    ("T1", "oldr", 1),
    ("R0", "i", -1),
    ("R1", "oldi", -1),
    ("S1", "u1", -1),
    ("S2", "u2", -1),
    ("S3", "u3", -1),
)


def _derive():
    # Eq16-18, solve the 5 coefficient constraints rather than the benchmark
    # closed formulas. Constant coefficient already equals 1.
    r, inductance = 0.171, 0.003521
    omega = math.tau * 200
    a = cmath.exp(complex(-r / inductance, -omega) * PERIOD)
    b = (1 - math.exp(-r / inductance * PERIOD)) / r * cmath.exp(-2j * omega * PERIOD)
    t = math.exp(-r / inductance * PERIOD)
    target = np.polynomial.polynomial.polymul([1.0, -t], [1.0, -3 * P, 3 * P**2, -(P**3)])
    matrix = np.array(
        [[1, 0, 0, 0, 0], [-a, 1, 0, b, 0], [0, -a, 1, 0, b], [0, 0, -a, 0, 0], [1, 1, 1, 0, 0]],
        dtype=complex,
    )
    s1, s2, s3, r0, r1 = np.linalg.solve(
        matrix, [target[1] + a, target[2], target[3], target[4], -1]
    )
    t0 = (r0 + r1) / (1 - t)
    t1 = -t * t0
    params = dict(S1=s1, S2=s2, S3=s3, R0=r0, R1=r1, T0=t0, T1=t1)
    den = np.polynomial.polynomial.polymul([1, -a], [1, s1, s2, s3])
    den[2:4] += b * np.array([r0, r1])
    num = np.array([b * t0, b * t1])
    desired = (1 - P) ** 3 * np.array([1, -t])
    if max(abs(den - target)) > 1e-12 or max(abs(num - desired)) > 1e-12:
        raise ValueError("Wang independent polynomial match differs")
    # Cancellation is reference-path only; disturbance numerator S is not
    # divisible by 1-t*x generically. Exact same root retained in denominator.
    sensitivity_at_cancelled = np.polynomial.polynomial.polyval(1 / t, [1, s1, s2, s3])
    return params, dict(
        bezout_max_error=float(max(abs(den - target))),
        reference_numerator_max_error=float(max(abs(num - desired))),
        disturbance_numerator_at_cancelled_root_abs=float(abs(sensitivity_at_cancelled)),
        t=t,
    )


def _exact_coefficients(spec):
    keys = tuple(spec["inputs"]) + tuple(spec["states"])
    n = len(keys) + 1

    def basis(k):
        return tuple(Fraction(int(i == keys.index(k) + 1)) for i in range(n))

    def const(v):
        return (Fraction(str(v)),) + (Fraction(0),) * (n - 1)

    env = {k: basis(k) for k in keys}
    env.update({k: const(v["value"]) for k, v in spec["parameters"].items()})
    expected = {}
    for axis in "dq":
        c = [Fraction(0)] * n
        for co, signal, sign in TERMS:
            real = Fraction(str(spec["parameters"][co + "d"]["value"]))
            imag = Fraction(str(spec["parameters"][co + "q"]["value"]))
            coefficients = (real, -imag) if axis == "d" else (imag, real)
            for suffix, value in zip("dq", coefficients, strict=True):
                c[keys.index(signal + suffix) + 1] += sign * value
        expected["cmd" + axis] = tuple(c)
        for state, source in (
            ("oldr", "r"),
            ("oldi", "i"),
            ("u1", "cmd"),
            ("u2", "u1"),
            ("u3", "u2"),
        ):
            expected["copy" + state + axis] = (
                expected["cmd" + axis] if source == "cmd" else basis(source + axis)
            )
    for eq in spec["equations"]:
        coefficients = _affine(ast.parse(eq["expr"], mode="eval").body, env)
        if coefficients != expected[eq["name"]]:
            raise ValueError("Wang exact affine equation differs")
        env[eq["name"]] = coefficients


def _reference(sample, old, params):
    values = sample | old
    u = sum(
        sign * params[name] * complex(values[sig + "d"], values[sig + "q"])
        for name, sig, sign in TERMS
    )
    result = dict(cmdd=u.real, cmdq=u.imag)
    for axis in "dq":
        for state, origin in (
            ("oldr", "r"),
            ("oldi", "i"),
            ("u1", "cmd"),
            ("u2", "u1"),
            ("u3", "u2"),
        ):
            result["copy" + state + axis] = (
                result["cmd" + axis] if origin == "cmd" else values[origin + axis]
            )
    return result


def _check(actual, expected):
    err = abs(actual - expected)
    if not math.isfinite(err) or err > 1e-7:
        raise ValueError("Wang independent complex recurrence mismatch")
    return float(err)


def confirm(document, source, sequence):
    if (
        document_hash(document) != MODEL
        or document_hash(source) != MANIFEST
        or source["source_sha256"] != SOURCE
        or document_hash(generate_algorithm(document["specification"], source)) != MODEL
    ):
        raise ValueError("wrong Wang reviewed generated model/source")
    if document_hash(sequence) != REVIEWED_INPUT_SEQUENCE:
        raise ValueError("wrong exact reviewed Wang native input sequence")
    spec = document["specification"]
    if spec["period_s"] != PERIOD or len(spec["equations"]) != 12 or len(spec["states"]) != 10:
        raise ValueError("Wang model clock/state identity differs")
    params, derived = _derive()
    gain_error = max(
        abs(params[name] - complex(*(spec["parameters"][name + ax]["value"] for ax in "dq")))
        for name in params
    )
    if gain_error > 1e-8 or derived["disturbance_numerator_at_cancelled_root_abs"] < 1e-8:
        raise ValueError("Wang independently derived coefficient/sensitivity differs")
    _exact_coefficients(spec)
    model = compile_model(spec, source)
    keys = tuple(spec["inputs"]) + tuple(spec["states"])
    vectors = [[0.0] * len(keys)]
    for i in range(len(keys)):
        for sign in (-1.0, 1.0):
            v = [0.0] * len(keys)
            v[i] = sign
            vectors.append(v)
    vectors.extend([[(i * 7 + k * 3) % 13 / 4 - 1.5 for i in range(len(keys))] for k in range(12)])
    witnesses = []
    arbitrary = 0.0
    for v in vectors:
        sample = dict(zip(spec["inputs"], v[:4], strict=True))
        old = dict(zip(spec["states"], v[4:], strict=True))
        preserved = old.copy()
        actual = model.step(sample, old)
        if old != preserved:
            raise ValueError("Wang model mutated old state")
        expected = _reference(sample, old, params)
        arbitrary = max(
            arbitrary, *(_check(actual["signals"][n], val) for n, val in expected.items())
        )
        for state, eq in spec["updates"].items():
            if actual["state"][state] != actual["signals"][eq]:
                raise ValueError("Wang state mapping differs")
        for port, eq in spec["outputs"].items():
            if actual["outputs"][port] != actual["signals"][eq]:
                raise ValueError("Wang output mapping differs")
        witness = sample | old
        for n, val in expected.items():
            witness[n], witness["reference_" + n] = actual["signals"][n], val
        witnesses.append(witness)
    columns, rows, receipt = run_generated(document, source, sequence)
    if len(rows) != 300:
        raise ValueError("Wang reviewed host input count differs")
    old = model.initial_state
    sequential = wrong_shift = 0.0
    for k, (sample, row) in enumerate(zip(sequence["inputs"], rows, strict=True)):
        o = dict(zip(columns, row, strict=True))
        if o["tick"] != k or o["time_s"] != k * PERIOD:
            raise ValueError("Wang time epoch differs")
        expected = _reference(sample, old, params)
        sequential = max(sequential, *(_check(o["equation." + n], v) for n, v in expected.items()))
        for state, eq in spec["updates"].items():
            sequential = max(
                sequential,
                _check(o["state_before." + state], old[state]),
                _check(o["state_after." + state], expected[eq]),
            )
        for port, eq in spec["outputs"].items():
            sequential = max(sequential, _check(o["output." + port], expected[eq]))
        # Incorrectly cascading new u into all three stored voltage histories.
        wrong_shift = max(
            wrong_shift,
            abs(o["state_after.u3d"] - expected["cmdd"]),
            abs(o["state_after.u3q"] - expected["cmdq"]),
        )
        old = {state: expected[eq] for state, eq in spec["updates"].items()}
    if wrong_shift < 0.01:
        raise ValueError("Wang simultaneous update negative not discriminating")
    return (
        dict(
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
                electrical_hz=200,
                design=2,
                p=P,
                source="Eq15–20 nominal unsaturated reference recurrence",
                disturbance_rejection_confirmed=False,
                author_antiwindup_confirmed=False,
                physical_voltage_epoch_confirmed=False,
                plant="exact reviewed native sample sequence; no physical plant admission",
            ),
            checks=dict(
                exact_affine=True,
                covered_equations=12,
                coordinates=14,
                independent_coefficient_max_error=float(gain_error),
                arbitrary_states=len(witnesses),
                arbitrary_max_error=arbitrary,
                sequential_ticks=len(rows),
                sequential_max_error=sequential,
                wrong_cascade_state_voltage_max_V=float(wrong_shift),
                **derived,
                lean="not_executed; exact affine arithmetic not a Lean theorem",
            ),
            existing_replay_receipt=receipt,
            closed_loop_admission="blocked_experimental_binding_only",
            scientific_acceptance="not_evaluated",
        ),
        witnesses,
        columns,
        rows,
    )

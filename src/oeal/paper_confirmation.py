"""Confirm a reviewed controller recurrence before it enters an OEAL study.

A confirmation is scoped to an independently specified profile. It cannot be
promoted from a generated model's self-report, an anchor, or a green CI result.
No arbitrary reference expression, tolerance, verifier, or admission flag is
accepted from the generated-model document.
"""

import ast
import csv
import hashlib
import math
from fractions import Fraction
from pathlib import Path

from oeal.agent_tools import record_ledger_object
from oeal.algorithm_model import compile_model
from oeal.ir import document_hash
from oeal.paper_pipeline import _write_json, generate_algorithm, run_generated
from oeal.paper_source import read_json, verify_source

PROFILE = "fang-mfcc-fixed-recurrence"
SOURCE = "389c099f8f15b68c923cd30dc6a56add0b0d9f45e816318752ffe5384f33f019"
INPUTS = {"i_d": "A", "i_q": "A", "r_d": "A", "r_q": "A", "v_d": "V", "v_q": "V"}
STATES = {"pd": "A", "pq": "A", "fd": "V", "fq": "V"}
PARAMETERS = {
    "g": ("A/V", 0.011111111111111113), "wt": ("1", .05),
    "b1r": ("1", .85), "b1i": ("1", -.15),
    "b2r": ("V/A", .9), "b2i": ("V/A", .7),
}
OUTPUTS = {"u_d": "ud", "u_q": "uq"}
UPDATES = {"pd": "pdn", "pq": "pqn", "fd": "fdn", "fq": "fqn"}
EQUATION_UNITS = {
    "ed": "A", "eq": "A", "pdn": "A", "pqn": "A",
    "fdn": "V", "fqn": "V", "ud": "V", "uq": "V",
}
KEYS = tuple(INPUTS) + tuple(STATES)
N = len(KEYS) + 1


def _constant(value):
    return (Fraction(str(value)),) + (Fraction(0),) * (N - 1)


def _basis(index):
    return tuple(Fraction(int(i == index + 1)) for i in range(N))


def _add(a, b):
    return tuple(x + y for x, y in zip(a, b, strict=True))


def _scale(a, c):
    return tuple(x * c for x in a)


def _sub(a, b):
    return _add(a, _scale(b, -1))


def _scalar(a):
    if any(a[1:]):
        raise ValueError("model confirmation requires affine expressions")
    return a[0]


def _affine(node, env):
    """Independent rational coefficient expansion; never execute source text."""
    if isinstance(node, ast.Name):
        return env[node.id]
    if isinstance(node, ast.Constant):
        return _constant(node.value)
    if isinstance(node, ast.UnaryOp):
        value = _affine(node.operand, env)
        return value if isinstance(node.op, ast.UAdd) else _scale(value, -1)
    if isinstance(node, ast.BinOp):
        a, b = _affine(node.left, env), _affine(node.right, env)
        if isinstance(node.op, ast.Add):
            return _add(a, b)
        if isinstance(node.op, ast.Sub):
            return _sub(a, b)
        if isinstance(node.op, ast.Mult):
            return _scale(b, _scalar(a)) if not any(a[1:]) else _scale(a, _scalar(b))
        if isinstance(node.op, ast.Div):
            divisor = _scalar(b)
            if divisor == 0:
                raise ValueError("singular affine equation")
            return _scale(a, 1 / divisor)
    raise ValueError("unsupported expression in independent affine confirmation")


def _profile_check(spec, source):
    if source["source_sha256"] != SOURCE or source["source_kind"] != "transcription":
        raise ValueError("profile requires the reviewed Fang equation transcription")
    if spec["id"] != "fang-mfcc-2024-p1" or spec["period_s"] != 1e-4:
        raise ValueError("model id or sample clock differs from reviewed profile")
    if spec["inputs"] != INPUTS or spec["outputs"] != OUTPUTS or spec["updates"] != UPDATES:
        raise ValueError("model port or old/new-state mapping differs from profile")
    if spec["states"] != {k: {"unit": u, "initial": 0} for k, u in STATES.items()}:
        raise ValueError("model state units or initialization differs from profile")
    if spec["parameters"] != {k: {"unit": u, "value": v}
                              for k, (u, v) in PARAMETERS.items()}:
        raise ValueError("model parameters differ from the reviewed fixed operating point")
    if {e["name"]: e["unit"] for e in spec["equations"]} != EQUATION_UNITS:
        raise ValueError("model equation coverage or units differ from profile")
    expected_scope = [
        "illustrative fixed electrical speed; g=Ts/9mH; P1 Table 2 gains; "
        "controller only; no saturation; prior voltage input is actual previous command"
    ]
    if spec["assumptions"] != expected_scope:
        raise ValueError("model assumptions differ from the reviewed scope")


def _complex_reference_affine():
    """Derive complex Eq. 12–13 independently in the rational affine domain."""
    v = {name: _basis(i) for i, name in enumerate(KEYS)}

    def pair(d, q):
        return v[d], v[q]

    def add(a, b):
        return _add(a[0], b[0]), _add(a[1], b[1])

    def sub(a, b):
        return _sub(a[0], b[0]), _sub(a[1], b[1])

    def mul(a, real, imag=0):
        return (_sub(_scale(a[0], real), _scale(a[1], imag)),
                _add(_scale(a[0], imag), _scale(a[1], real)))

    g = Fraction("0.011111111111111113")
    w = Fraction("0.05")
    i, p, f = pair("i_d", "i_q"), pair("pd", "pq"), pair("fd", "fq")
    e = sub(i, p)
    pn = sub(sub(add(mul(i, 1, -w), mul(pair("v_d", "v_q"), g)),
                 mul(f, g)), mul(e, Fraction(".85"), Fraction("-.15")))
    fn = sub(f, mul(e, Fraction(".9"), Fraction(".7")))
    u = add(mul(sub(pair("r_d", "r_q"), mul(pn, 1, -w)), 1 / g), fn)
    return dict(zip(EQUATION_UNITS, (*e, *pn, *fn, *u), strict=True))


def _complex_reference(sample, state):
    # Separate floating complex recurrence from both the scalar compiler and
    # the rational affine checker; each state/output/equation is compared.
    i = complex(sample["i_d"], sample["i_q"])
    r = complex(sample["r_d"], sample["r_q"])
    prev = complex(sample["v_d"], sample["v_q"])
    p = complex(state["pd"], state["pq"])
    f = complex(state["fd"], state["fq"])
    g = 0.0001 / .009
    c = 1 - .05j
    e = i - p
    pn = c * i + g * prev - g * f - (.85 - .15j) * e
    fn = f - (.9 + .7j) * e
    voltage = (r - c * pn) / g + fn
    return dict(zip(EQUATION_UNITS, (
        e.real, e.imag, pn.real, pn.imag, fn.real, fn.imag,
        voltage.real, voltage.imag,
    ), strict=True))


def _check_numeric(actual, expected, unit, errors):
    delta = abs(actual - expected)
    errors[unit] = max(errors[unit], delta)
    if not math.isclose(actual, expected, rel_tol=1e-12, abs_tol=1e-11):
        raise ValueError("generated runtime differs from independent reference")


def confirm_generated(document, source, profile=PROFILE):
    """Return a scoped confirmation and raw runtime witnesses, not plant admission."""
    if profile == "hinkkanen-syrm-eq24":
        from oeal.hinkkanen_confirmation import confirm

        return confirm(document, source)
    if profile != PROFILE:
        raise ValueError("no reviewed confirmation profile for this algorithm")
    if not isinstance(document, dict) or "specification" not in document:
        raise ValueError("missing generated model specification")
    spec = document["specification"]
    if document_hash(document) != document_hash(generate_algorithm(spec, source)):
        raise ValueError("generated model differs from verified compilation")
    _profile_check(spec, source)
    model = compile_model(spec, source)
    env = {k: _basis(i) for i, k in enumerate(KEYS)}
    env.update({k: _constant(v) for k, (_, v) in PARAMETERS.items()})
    expected_affine = _complex_reference_affine()
    for equation in model.description["equations"]:
        name = equation["name"]
        env[name] = _affine(ast.parse(equation["expr"], mode="eval").body, env)
        if env[name] != expected_affine[name]:
            raise ValueError(f"independent affine coefficient mismatch: {name}")

    errors = {"A": 0.0, "V": 0.0}
    witnesses = []
    # Exercise arbitrary old states, not only trajectories reachable from zero.
    # Basis cases detect cross-coupling/sign errors, dense cases exercise cancellation.
    vectors = [[0.0] * len(KEYS)]
    for i in range(len(KEYS)):
        for sign in (-1, 1):
            row = [0.0] * len(KEYS)
            row[i] = float(sign) * .1
            vectors.append(row)
    vectors.extend([
        [((i * 7 + k * 3) % 13 - 6) * .013 for i in range(len(KEYS))]
        for k in range(12)
    ])
    for index, vector in enumerate(vectors):
        data = dict(zip(KEYS, vector, strict=True))
        sample = {name: data[name] for name in INPUTS}
        state = {name: data[name] for name in STATES}
        old = state.copy()
        actual = model.step(sample, state)
        expect = _complex_reference(sample, old)
        if state != old:
            raise ValueError("old state mutated")
        values = {"case": index, **{f"input.{k}": v for k, v in sample.items()},
                  **{f"state_before.{k}": v for k, v in old.items()}}
        for name, unit in EQUATION_UNITS.items():
            got, ref = actual["signals"][name], expect[name]
            _check_numeric(got, ref, unit, errors)
            values[f"equation.{name}"] = got
            values[f"reference.{name}"] = ref
        for port, signal in OUTPUTS.items():
            _check_numeric(actual["outputs"][port], expect[signal], "V", errors)
            values[f"output.{port}"] = actual["outputs"][port]
        for port, signal in UPDATES.items():
            _check_numeric(actual["state"][port], expect[signal], STATES[port], errors)
            values[f"state_after.{port}"] = actual["state"][port]
        witnesses.append(values)

    # Reuse the existing OEAL paper replay output and independently propagate
    # old state through a held-out, nonzero signed sequence.
    sequence = {"inputs": [
        {name: ((k * 11 + i * 7) % 19 - 9) * .004
         for i, name in enumerate(INPUTS)}
        for k in range(120)
    ]}
    columns, rows, replay = run_generated(document, source, sequence)
    state = dict.fromkeys(STATES, 0.0)
    for sample, row in zip(sequence["inputs"], rows, strict=True):
        observed = dict(zip(columns, row, strict=True))
        expect = _complex_reference(sample, state)
        for name, unit in EQUATION_UNITS.items():
            _check_numeric(observed[f"equation.{name}"], expect[name], unit, errors)
        for port, signal in OUTPUTS.items():
            _check_numeric(observed[f"output.{port}"], expect[signal], "V", errors)
        for port, signal in UPDATES.items():
            _check_numeric(observed[f"state_before.{port}"], state[port], STATES[port], errors)
            _check_numeric(observed[f"state_after.{port}"], expect[signal], STATES[port], errors)
        state = {name: expect[signal] for name, signal in UPDATES.items()}

    report = {
        "schema": "oeal.algorithm-confirmation/1",
        "profile": profile,
        "model_sha256": document_hash(document),
        "source_manifest_sha256": document_hash(source),
        "source_sha256": SOURCE,
        "verifier_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "compiler_sha256": hashlib.sha256(
            Path(__file__).with_name("algorithm_model.py").read_bytes()
        ).hexdigest(),
        "publisher_source": "https://www.mdpi.com/1996-1073/17/11/2649",
        "equations": "12–13; P1 gains from Table 2",
        "source_kind": "reviewed_transcription_not_original_pdf",
        "model_confirmation": "confirmed_scoped_recurrence",
        "scope": {
            "period_s": 1e-4, "electrical_rad_s": 500.0,
            "prior_voltage": "previous controller command u[k-1]; not measured PWM voltage",
            "limiting": "unsaturated only",
            "plant": "none in this confirmation",
            "parameter_point": "illustrative fixed g=Ts/9mH; not full Table 2 reproduction",
        },
        "checks": {
            "source_anchor_and_units": "passed",
            "exact_affine_coefficients": {
                "equations": len(EQUATION_UNITS), "coefficients_each": N,
                "old_state_inputs": len(KEYS), "zero_residual": True,
                "method": "exact rational coefficients in independent complex expansion",
            },
            "runtime": {
                "arbitrary_state_cases": len(witnesses), "sequential_ticks": len(rows),
                "max_abs_error_by_unit": errors,
            },
            "lean": "not_executed; rational checker is not a Lean theorem",
            "closed_loop_stability_and_robustness": "not_evaluated_by_this_profile",
            "saturation_and_applied_voltage_epoch": "not_confirmed",
        },
        "closed_loop_admission": "blocked_pending_plant_binding_and_independent_validation",
        "scientific_acceptance": "not_evaluated",
        "existing_replay_receipt": replay,
        "input_sequence_sha256": document_hash(sequence),
    }
    return report, witnesses, columns, rows


def confirm_file(model_path: Path, manifest_path: Path, paper: Path, output: Path,
                 profile=PROFILE, *, ledger_dir: Path | None = None):
    """One immutable output directory; all files remain local to the caller."""
    source = verify_source(read_json(manifest_path), paper)
    report, witnesses, columns, rows = confirm_generated(read_json(model_path), source, profile)
    output.mkdir(parents=True, exist_ok=False)
    for path, fields, records in (
        (output / "independent-cases.csv", list(witnesses[0]),
         [list(row.values()) for row in witnesses]),
        (output / "trace.csv", columns, rows),
    ):
        with path.open("x", encoding="utf-8", newline="") as stream:
            writer = csv.writer(stream)
            writer.writerow(fields)
            writer.writerows(records)
        report[path.stem + "_sha256"] = hashlib.sha256(path.read_bytes()).hexdigest()
    ledger = ledger_dir if ledger_dir is not None else output / "ledger"
    ledger.mkdir(parents=True, exist_ok=True)
    # The same immutable content-addressed storage used by StudyTools.
    record = {"algorithm_confirmation": report}
    ledger_sha = record_ledger_object(ledger, record)
    report["ledger_object_sha256"] = ledger_sha
    _write_json(output / "confirmation.json", report)
    return output / "confirmation.json"

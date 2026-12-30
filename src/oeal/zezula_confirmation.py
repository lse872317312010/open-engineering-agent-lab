"""Fixed Zezula phase-a rotating fault recurrence; no plant or observer certification."""

import ast
import hashlib
import math
from fractions import Fraction
from pathlib import Path

from oeal.algorithm_model import compile_model
from oeal.ir import document_hash
from oeal.paper_pipeline import generate_algorithm, run_generated

PROFILE = "zezula-rotating-isc-fixed-recurrence"
DOI = "10.1109/TIE.2026.3755345"
SOURCE = "d4c36bd1defb33e3129d81b90ae4a2432c54fcbd088b6c83b1794fedbbb0dadc"
MANIFEST = "2ea828e2f0c387c7687cfcf9e48a82cd00f4e04a909967594723619874ea15fa"
PDF = "8ae073fcafa32adc0d50608018b52bc6054f9b3f6785551067610a51d556f4c1"
MODELS = {
    0.456: "37a84e260d0c4fc03c09a26e56e202c9aa3a8f26d5b620dac913ddafa2dfbd16",
    0.0614: "eaeb3d1265661f0935b9770fd3bf59c7ad56ddf7ce2e6dfc5cd1dcc617ffbed7",
    0.0200: "c5e188c1bd86be7f8604670dc6cacdfe47ca05299b5de901b558a580ce4c493d",
    0.0161: "1510b166af1b84f8908682b16637e96051b266ecff95e4ec98b5b309a985aaf7",
}
PERIOD = 0.0001
INPUTS = dict(c="1", s="1", ud="V", uq="V", idh="A", iqh="A")
OUTPUTS = dict(id="d", iq="q", if_next="n")
STATE = dict(f=dict(unit="A", initial=0.0))


def _mul(left, right):
    out = {}
    for ka, va in left.items():
        for kb, vb in right.items():
            key = tuple(sorted(ka + kb))
            out[key] = out.get(key, Fraction(0)) + va * vb
    return {k: v for k, v in out.items() if v}


def _poly(node, constants):
    """Exact rational polynomial, only reviewed scalar symbols and +,-,*."""
    if isinstance(node, ast.Name):
        if node.id in constants:
            return {(): constants[node.id]}
        if node.id in (*INPUTS, "f"):
            return {(node.id,): Fraction(1)}
    if isinstance(node, ast.BinOp) and isinstance(node.op, (ast.Add, ast.Sub, ast.Mult)):
        left, right = _poly(node.left, constants), _poly(node.right, constants)
        if isinstance(node.op, ast.Mult):
            return _mul(left, right)
        for key, value in right.items():
            left[key] = left.get(key, Fraction(0)) + (
                value if isinstance(node.op, ast.Add) else -value
            )
        return {k: v for k, v in left.items() if v}
    raise ValueError("unreviewed polynomial node")


def _derive(rsc):
    # Eq5, Table I fixed sigma=.24, ns=3, np=1. Independent rational
    # resistance/inductance and scalar RC solution, not benchmark coefficients.
    sigma, rs = Fraction("0.24"), Fraction("0.630")
    rf = rs * (1 - 2 * sigma / 9) + 3 * Fraction(str(rsc)) / sigma
    lf = sigma / 9 * (4 * Fraction("0.00168") + 3 * Fraction("0.00137"))
    return float(rf), float(lf), float(2 * sigma / 9)


def _reference(sample, old, rf, lf, g):
    c, s = sample["c"], sample["s"]
    u = c * sample["ud"] - s * sample["uq"]
    target = u / rf
    nxt = target + (old - target) * math.exp(-PERIOD * rf / lf)
    return dict(id=sample["idh"] + g * c * old, iq=sample["iqh"] - g * s * old, if_next=nxt)


def _check(actual, expected):
    error = abs(actual - expected)
    if not math.isfinite(error) or error > 1e-11:
        raise ValueError("Zezula independent recurrence mismatch")
    return error


def confirm(document, source):
    """Verify one of four archived compiled descriptions and its recurrence."""
    if (
        not isinstance(document, dict)
        or "specification" not in document
        or document_hash(source) != MANIFEST
        or source["source_sha256"] != SOURCE
        or source["citation"] != DOI
        or source["source_kind"] != "transcription"
    ):
        raise ValueError("wrong Zezula source or generated model")
    spec = document["specification"]
    if document_hash(document) != document_hash(generate_algorithm(spec, source)):
        raise ValueError("Zezula generated model differs from compilation")
    dh = document_hash(document["description"])
    rsc = next((r for r, h in MODELS.items() if h == dh), None)
    if rsc is None:
        raise ValueError("Zezula description not among four sealed models")
    if (
        spec["period_s"] != PERIOD
        or spec["inputs"] != INPUTS
        or spec["outputs"] != OUTPUTS
        or spec["states"] != STATE
        or spec["updates"] != {"f": "n"}
    ):
        raise ValueError("Zezula clock, unit or old state mapping differs")
    rf, lf, g = _derive(rsc)
    p = spec["parameters"]
    a = math.exp(-PERIOD * rf / lf)
    b = (1 - a) / rf
    coefficient_error = max(_check(p[n]["value"], v) for n, v in (("a", a), ("b", b), ("g", g)))
    qa, qb, qg = (Fraction(p[n]["value"]) for n in ("a", "b", "g"))
    expect = {
        "n": {("f",): qa, ("c", "ud"): qb, ("s", "uq"): -qb},
        "d": {("idh",): Fraction(1), ("c", "f"): qg},
        "q": {("iqh",): Fraction(1), ("f", "s"): -qg},
    }
    for eq in spec["equations"]:
        if (
            _poly(ast.parse(eq["expr"], mode="eval").body, dict(a=qa, b=qb, g=qg))
            != expect[eq["name"]]
        ):
            raise ValueError("Zezula exact bilinear coefficient mismatch")
    model = compile_model(spec, source)
    witnesses = []
    max_error = max_wrong = 0.0
    for k in range(32):
        theta = k * math.tau / 16
        sample = dict(
            c=math.cos(theta),
            s=math.sin(theta),
            ud=(k % 5 - 2) * 3.0,
            uq=(k % 7 - 3) * 2.0,
            idh=-1.0,
            iqh=4.5,
        )
        old = (k % 9 - 4) * 0.7
        got = model.step(sample, {"f": old})
        reference = _reference(sample, old, rf, lf, g)
        max_error = max(
            max_error,
            *(_check(got["outputs"][n], v) for n, v in reference.items()),
            _check(got["state"]["f"], reference["if_next"]),
        )
        wrong = _reference(sample, reference["if_next"], rf, lf, g)
        max_wrong = max(
            max_wrong,
            abs(got["outputs"]["id"] - wrong["id"]),
            abs(got["outputs"]["iq"] - wrong["iq"]),
        )
        witness = sample | {"old_f": old}
        for n, v in reference.items():
            witness[n], witness["reference_" + n] = got["outputs"][n], v
        witnesses.append(witness)
    sequence = {
        "inputs": [
            dict(
                c=math.cos(k * 1400 * PERIOD),
                s=math.sin(k * 1400 * PERIOD),
                ud=-11.5,
                uq=14.5,
                idh=-1.0,
                iqh=4.5,
            )
            for k in range(160)
        ]
    }
    columns, rows, receipt = run_generated(document, source, sequence)
    old = 0.0
    seq_error = seq_wrong = 0.0
    for k, (sample, row) in enumerate(zip(sequence["inputs"], rows, strict=True)):
        obs = dict(zip(columns, row, strict=True))
        if obs["tick"] != k or obs["time_s"] != k * PERIOD:
            raise ValueError("Zezula clock mismatch")
        ref = _reference(sample, old, rf, lf, g)
        seq_error = max(
            seq_error,
            _check(obs["state_before.f"], old),
            _check(obs["state_after.f"], ref["if_next"]),
            *(_check(obs["output." + n], v) for n, v in ref.items()),
        )
        wrong = _reference(sample, ref["if_next"], rf, lf, g)
        seq_wrong = max(
            seq_wrong, abs(obs["output.id"] - wrong["id"]), abs(obs["output.iq"] - wrong["iq"])
        )
        old = ref["if_next"]
    if min(max_wrong, seq_wrong) < 1e-3:
        raise ValueError("old/new state negative not discriminating")
    report = dict(
        schema="oeal.algorithm-confirmation/1",
        profile=PROFILE,
        model_sha256=document_hash(document),
        archived_description_sha256=dh,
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
            rsc_ohm=rsc,
            rf_ohm=rf,
            lf_h=lf,
            period_s=PERIOD,
            phase="a",
            sigma=0.24,
            ns=3,
            np=1,
            initial_f_A=0.0,
            voltage="issued voltage; measured terminal voltage not certified",
            physical_angle_epoch_verified=False,
            observer_verified=False,
            source_hardware_verified=False,
        ),
        checks=dict(
            exact_rational_bilinear=True,
            covered_equations=3,
            coefficient_max_abs_error=coefficient_error,
            arbitrary_states=len(witnesses),
            arbitrary_state_max_error_A=max_error,
            arbitrary_wrong_epoch_max_A=max_wrong,
            sequential_ticks=len(rows),
            sequential_max_error_A=seq_error,
            sequential_wrong_epoch_max_A=seq_wrong,
            lean="not_executed; exact polynomial arithmetic not a Lean theorem",
        ),
        existing_replay_receipt=receipt,
        closed_loop_admission="blocked_experimental_binding_only",
        scientific_acceptance="not_evaluated",
    )
    return report, witnesses, columns, rows

"""Source-bound Briz complex vector PI recurrence; no digital hardware claim."""

import ast
import cmath
import hashlib
import math
from fractions import Fraction
from pathlib import Path

from oeal.algorithm_model import compile_model
from oeal.ir import document_hash
from oeal.paper_pipeline import generate_algorithm, run_generated

PROFILE = "briz-complex-vector-pi-held-projection"
MODEL = "fa6061171c62e68b13ac2ba99db24a16657009129dffd45d94fba503c15d64dc"
MANIFEST = "8b9254b43334472c357638ea8f998d7f4faacb92e243f93578c173cf1379143d"
SOURCE = "35461e2a1a05bb652515a72c64ed5e115f064f2dd3f3879474b156eb34c7313d"
PDF = "4a9eceec77308795d1db86506f5a90f2777018a0abeff42d375c64e1dd56aa10"
PERIOD = 0.0001
R, L, BW = 1.1, 0.0037, math.tau * 200
VARS = ("ed", "eq", "omega", "zd", "zq")


def _poly(node, constants):
    """Exact fixed bilinear scalar terms; no evaluator beyond reviewed +,-,*."""
    if isinstance(node, ast.Name):
        if node.id in constants:
            return {(): constants[node.id]}
        if node.id in VARS:
            return {(node.id,): Fraction(1)}
    if isinstance(node, ast.BinOp):
        a, b = _poly(node.left, constants), _poly(node.right, constants)
        if isinstance(node.op, ast.Mult):
            out = {}
            for x, u in a.items():
                for y, v in b.items():
                    key = tuple(sorted(x + y))
                    out[key] = out.get(key, Fraction(0)) + u * v
            return {k: v for k, v in out.items() if v}
        if isinstance(node.op, (ast.Add, ast.Sub)):
            for k, v in b.items():
                a[k] = a.get(k, Fraction(0)) + (v if isinstance(node.op, ast.Add) else -v)
            return {k: v for k, v in a.items() if v}
    raise ValueError("unreviewed Briz polynomial term")


def _expected(p):
    kp, ki, h = (Fraction(str(p[k]["value"])) for k in ("kp", "ki", "period_s"))
    return {
        "vd": {("ed",): kp, ("zd",): Fraction(1)},
        "vq": {("eq",): kp, ("zq",): Fraction(1)},
        "zd_next": {("zd",): Fraction(1), ("ed",): h * ki, ("eq", "omega"): -h * kp},
        "zq_next": {("zq",): Fraction(1), ("eq",): h * ki, ("ed", "omega"): h * kp},
    }


def _reference(sample, old):
    kp, ki = BW * L, BW * R
    e = complex(sample["ed"], sample["eq"])
    z = complex(old["zd"], old["zq"])
    cmd = kp * e + z
    nxt = z + PERIOD * (ki + 1j * sample["omega"] * kp) * e
    return dict(vd=cmd.real, vq=cmd.imag, zd_next=nxt.real, zq_next=nxt.imag)


def _check(actual, expected):
    e = abs(actual - expected)
    if not math.isfinite(e) or e > 1e-10:
        raise ValueError("Briz independent complex recurrence differs")
    return e


def confirm(document, source):
    if (
        document_hash(document) != MODEL
        or document_hash(source) != MANIFEST
        or source["source_sha256"] != SOURCE
        or document_hash(generate_algorithm(document["specification"], source)) != MODEL
    ):
        raise ValueError("wrong Briz fixed model/source")
    spec = document["specification"]
    p = spec["parameters"]
    if spec["period_s"] != PERIOD or len(spec["equations"]) != 4:
        raise ValueError("Briz clock/equations differ")
    constants = {k: Fraction(str(v["value"])) for k, v in p.items()}
    ref = _expected(p)
    for eq in spec["equations"]:
        if _poly(ast.parse(eq["expr"], mode="eval").body, constants) != ref[eq["name"]]:
            raise ValueError("Briz exact bilinear coefficient differs")
    coeff = max(_check(p["kp"]["value"], BW * L), _check(p["ki"]["value"], BW * R))
    # Continuous zero matches pole; Euler PI zero is not the exact sampled RL pole.
    roots = []
    for omega in (0.0, math.tau * 50, math.tau * 200, -math.tau * 200):
        plant = -R / L - 1j * omega
        zero = -(BW * R + 1j * omega * BW * L) / (BW * L)
        sampled = cmath.exp(plant * PERIOD)
        euler_zero = 1 + zero * PERIOD
        roots.append(
            dict(
                omega_rad_s=omega,
                continuous_difference=abs(plant - zero),
                sampled_zero_pole_difference=abs(sampled - euler_zero),
            )
        )
    if (
        max(r["continuous_difference"] for r in roots) > 1e-12
        or roots[2]["sampled_zero_pole_difference"] < 1e-3
    ):
        raise ValueError("Briz continuous/discrete cancellation witness differs")
    model = compile_model(spec, source)
    witnesses = []
    max_error = wrong_sign = wrong_epoch = 0.0
    for k in range(40):
        sample = dict(
            ed=(k % 7 - 3) * 0.3,
            eq=(k % 11 - 5) * 0.2,
            omega=(0.0, math.tau * 50, math.tau * 200, -math.tau * 200)[k % 4],
        )
        old = dict(zd=(k % 9 - 4) * 0.7, zq=(k % 5 - 2) * 0.9)
        out = model.step(sample, old)
        expect = _reference(sample, old)
        max_error = max(max_error, *(_check(out["signals"][n], v) for n, v in expect.items()))
        minus = _reference(sample | {"omega": -sample["omega"]}, old)
        wrong_sign = max(
            wrong_sign,
            abs(minus["zd_next"] - expect["zd_next"]),
            abs(minus["zq_next"] - expect["zq_next"]),
        )
        wrong_epoch = max(
            wrong_epoch, abs(expect["zd_next"] - old["zd"]), abs(expect["zq_next"] - old["zq"])
        )
        witness = sample | old
        for n, v in expect.items():
            witness[n], witness["reference_" + n] = out["signals"][n], v
        witnesses.append(witness)
    sequence = {
        "inputs": [
            dict(
                ed=(k % 13 - 6) * 0.2,
                eq=(k % 17 - 8) * 0.1,
                omega=(0.0, math.tau * 50, math.tau * 200, -math.tau * 200)[(k // 60) % 4],
            )
            for k in range(240)
        ]
    }
    columns, rows, receipt = run_generated(document, source, sequence)
    old = model.initial_state
    max_seq = 0.0
    for k, (sample, row) in enumerate(zip(sequence["inputs"], rows, strict=True)):
        o = dict(zip(columns, row, strict=True))
        if o["tick"] != k or o["time_s"] != k * PERIOD:
            raise ValueError("Briz sample clock differs")
        expected = _reference(sample, old)
        max_seq = max(max_seq, *(_check(o["equation." + n], v) for n, v in expected.items()))
        for state, eq in spec["updates"].items():
            max_seq = max(
                max_seq,
                _check(o["state_before." + state], old[state]),
                _check(o["state_after." + state], expected[eq]),
            )
        old = {state: expected[eq] for state, eq in spec["updates"].items()}
    if min(wrong_sign, wrong_epoch) < 0.01:
        raise ValueError("Briz sign and epoch negatives not discriminating")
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
                source="Fig9/Eq9 continuous complex PI, Table I matched RL",
                projection="Euler integrator; old-state output; d+jq coordinate",
                digital_zero_pole_cancellation_confirmed=False,
                author_clock_confirmed=False,
                plant="none in main recurrence; separate historical native trace",
            ),
            checks=dict(
                exact_bilinear=True,
                covered_equations=4,
                arbitrary_states=len(witnesses),
                gain_max_error=coeff,
                arbitrary_max_error_V=max_error,
                sequential_ticks=len(rows),
                sequential_max_error_V=max_seq,
                wrong_rotation_sign_integral_max_V=wrong_sign,
                wrong_new_state_output_max_V=wrong_epoch,
                continuous_vs_discrete_roots=roots,
                lean="not_executed; exact bilinear arithmetic not a theorem",
            ),
            existing_replay_receipt=receipt,
            closed_loop_admission="blocked_experimental_binding_only",
            scientific_acceptance="not_evaluated",
        ),
        witnesses,
        columns,
        rows,
    )

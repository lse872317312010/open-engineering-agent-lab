"""Han Eq22/24 discrete linear ESO; fixed source-held component confirmation."""

import ast
import hashlib
import math
from fractions import Fraction
from pathlib import Path

from oeal.algorithm_model import compile_model
from oeal.ir import document_hash
from oeal.paper_confirmation import _affine, _basis, _constant
from oeal.paper_pipeline import generate_algorithm, run_generated

PROFILE = "han-linear-eso-eq22-24-held"
MODEL = "89d2274ff4971f102d3e72f5ae8aca9c1fc563e64b0cacbb71e5a654a3b521a2"
MANIFEST = "e05649b41dc0d7792a8b8a437e0437b7f5a8ba78e47ea4f4fbb85144c38ce345"
SOURCE = "10f355f7a88262761de9a040f964f6240cd187328d8ac6d07dad8877102dfcf4"
PDF = "998033a7bb6c45cc25f52f9181d655ad678179b810473bfd318934c42c282e51"
H = 0.002
NAMES = ("y", "acc", "z1", "z2", "z3")


def _schur(a, b, c):
    """Exact Schur recursion for det(zI-F), scaled state (z1,h*z2,h²*z3).

    F=[[1-a,1,0],[-b,1,1],[-c,0,1]].
    strict |leading|>|constant| at each stage is necessary and sufficient.
    """
    poly = [Fraction(1), a - 3, 3 - 2 * a + b, -1 + a - b + c]
    work = poly[:]
    margins = []
    for _ in range(3):
        lead, tail = work[0], work[-1]
        margin = lead * lead - tail * tail
        margins.append(margin)
        if margin <= 0:
            break
        work = [lead * x - tail * y for x, y in zip(work, reversed(work), strict=True)][:-1]
    return dict(
        characteristic=[str(v) for v in poly],
        schur_margins=[str(v) for v in margins],
        strictly_inside_unit_circle=len(margins) == 3 and all(v > 0 for v in margins),
    )


def _ref(sample, old):
    # Independently normalized state coordinates, gain scales 1, 1/3, 1/32.
    x, v, f = old["z1"], H * old["z2"], H * H * old["z3"]
    y, u = sample["y"], H * H * sample["acc"]
    error = x - y
    return dict(
        error=error,
        z1_next=y + v,
        z2_next=(v + f + u - error / 3) / H,
        z3_next=(f - error / 32) / (H * H),
        disturbance=old["z3"],
    )


def _error(actual, expected, name):
    # Compare normalized position/speed/acceleration quantities.
    scale = H if name == "z2_next" else H * H if name in ("z3_next", "disturbance") else 1.0
    error = abs(actual - expected) * scale
    if not math.isfinite(error) or error > 1e-10:
        raise ValueError("Han independent normalized recurrence differs")
    return error


def confirm(document, source):
    if (
        document_hash(document) != MODEL
        or document_hash(source) != MANIFEST
        or source["source_sha256"] != SOURCE
        or document_hash(generate_algorithm(document["specification"], source)) != MODEL
    ):
        raise ValueError("wrong Han reviewed model/source")
    spec = document["specification"]
    p = spec["parameters"]
    h, a, b, c = (Fraction(str(p[key]["value"])) for key in ("period_s", "beta1", "beta2", "beta3"))
    if (
        h != Fraction(1, 500)
        or a != 1
        or abs(float(h * b - Fraction(1, 3))) > 1e-15
        or h * h * c != Fraction(1, 32)
    ):
        raise ValueError("Han Eq24 discrete gains differ")
    # Expand exact stored decimal affine coefficients, separate from mathematical ideal gains.
    expected = {
        "error": (-1, 0, 1, 0, 0),
        "z1_next": (a, 0, 1 - a, h, 0),
        "z2_next": (b, h, -b, 1, h),
        "z3_next": (c, 0, -c, 0, 1),
        "disturbance": (0, 0, 0, 0, 1),
    }
    env = {k: _basis(i) for i, k in enumerate(NAMES)}
    env.update({k: _constant(v["value"]) for k, v in p.items()})
    for eq in spec["equations"]:
        actual = _affine(ast.parse(eq["expr"], mode="eval").body, env)
        if actual[0] or tuple(actual[1:6]) != expected[eq["name"]] or any(actual[6:]):
            raise ValueError("Han affine coefficient differs")
        env[eq["name"]] = actual
    ideal = _schur(Fraction(1), Fraction(1, 3), Fraction(1, 32))
    stored = _schur(a, h * b, h * h * c)
    wrong_h = _schur(a * h, h * h * b, h * h * h * c)
    if (
        not ideal["strictly_inside_unit_circle"]
        or not stored["strictly_inside_unit_circle"]
        or wrong_h["strictly_inside_unit_circle"]
    ):
        raise ValueError("Han exact Schur certificate/negative differs")
    model = compile_model(spec, source)
    witnesses = []
    maximum = wrong_epoch = wrong_gain = 0.0
    for k in range(48):
        sample = dict(y=(k % 11 - 5) * 0.2, acc=(k % 7 - 3) * 12.0)
        old = dict(z1=(k % 9 - 4) * 0.25, z2=(k % 13 - 6) * 20.0, z3=(k % 5 - 2) * 200.0)
        real = model.step(sample, old)
        ref = _ref(sample, old)
        w = sample | old
        for n, v in ref.items():
            got = real["signals"][n]
            maximum = max(maximum, _error(got, v, n))
            w[n], w["reference_" + n] = got, v
        wrong_epoch = max(wrong_epoch, abs(ref["z3_next"] - old["z3"]))
        wrong_gain = max(wrong_gain, abs((1 - H) * (old["z1"] - sample["y"])))
        witnesses.append(w)
    # Repeat the existing classic_paper_components held-input fixture; not native plant data.
    seq = {
        "inputs": [
            dict(y=math.sin(0.01 * k) + (1.0 if k >= 2000 else 0.0), acc=7.0 * math.cos(0.024 * k))
            for k in range(4000)
        ]
    }
    cols, rows, receipt = run_generated(document, source, seq)
    old = model.initial_state
    replay = 0.0
    for k, (sample, row) in enumerate(zip(seq["inputs"], rows, strict=True)):
        d = dict(zip(cols, row, strict=True))
        if d["tick"] != k or d["time_s"] != k * H:
            raise ValueError("Han sample clock differs")
        ref = _ref(sample, old)
        for name, v in ref.items():
            replay = max(replay, _error(d["equation." + name], v, name))
        for state, eq in spec["updates"].items():
            replay = max(
                replay,
                _error(d["state_before." + state], old[state], eq),
                _error(d["state_after." + state], ref[eq], eq),
            )
        old = {state: ref[eq] for state, eq in spec["updates"].items()}
    if wrong_epoch < 1 or wrong_gain < 0.1:
        raise ValueError("Han wrong epoch/gain negative not discriminating")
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
            input_sequence_sha256=document_hash(seq),
            model_confirmation="confirmed_scoped_recurrence",
            scope=dict(
                period_s=H,
                source="Eq22/24 linear discrete ESO only",
                projection="normalized displacement; b*u held input; old-state disturbance",
                author_clock_confirmed=False,
                plant="none; prior synthetic host sequence",
                nonlinear_adrc_confirmed=False,
                source_td_interpretation_confirmed=False,
            ),
            checks=dict(
                exact_affine=True,
                covered_equations=5,
                arbitrary_states=len(witnesses),
                arbitrary_normalized_max_error=maximum,
                sequential_ticks=len(rows),
                sequential_normalized_max_error=replay,
                exact_source_ideal_schur=ideal,
                exact_stored_gain_schur=stored,
                wrong_h_multiplied_gains_schur=wrong_h,
                wrong_new_state_disturbance_max_per_s2=wrong_epoch,
                wrong_h_multiplied_position_update_max=wrong_gain,
                lean="not_executed; explicit rational Schur recursion",
            ),
            existing_replay_receipt=receipt,
            closed_loop_admission="blocked_experimental_binding_only",
            scientific_acceptance="not_evaluated",
        ),
        witnesses,
        cols,
        rows,
    )

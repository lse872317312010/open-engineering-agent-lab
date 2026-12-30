"""Fixed source-bound Zhang Eq10 feedback recurrence confirmation, not plant admission.

This explicit profile is independently reviewable before dispatch registration.
It returns the existing common algorithm-confirmation tuple.
"""

import ast
import hashlib
import math
from pathlib import Path

from oeal.algorithm_model import compile_model
from oeal.ir import document_hash
from oeal.paper_confirmation import _affine, _basis, _constant
from oeal.paper_pipeline import generate_algorithm, run_generated
from oeal.paper_source import validate_anchors

PROFILE = "zhang-flywheel-eq10-fixed-recurrence"
DOI = "10.3390/en13061458"
SOURCE = "e1e810cc0b2f45045f713ec5c5ffd029052f6e0e658cad55d9baf04882ba4e85"
SOURCE_MANIFEST = "b687a987fde2e64b7e7aec8b94c2e936acfee7ac4820445b000734fba896b71d"
REVIEWED_PDF = "17a7e9c617c7c28e1fd070e8bc7ddbdc456bf00ef556a3689c4129e10c50907e"
MODEL_ID = "zhang-flywheel-eq10"
PERIOD = 0.0002
RPM = 12000
R, L = 0.17, 0.00352
FACTOR = 500
# Exact parameter values of the previously reviewed generated nominal case.
# The independent source formula below checks these, not a guessed parameter fit.
PARAMETERS = {
    "gr": dict(value=4.845277585838735, unit="V/A"),
    "gi": dict(value=2.6637138939801988, unit="V/A"),
    "hr": dict(value=-5.304012820791694, unit="V/A"),
    "hi": dict(value=-1.3618390272102352, unit="V/A"),
}
INPUTS = ("i_d", "i_q", "r_d", "r_q")
STATES = {"old_u_d": "V", "old_u_q": "V", "old_e_d": "A", "old_e_q": "A"}
EQUATIONS = {"e_d": "A", "e_q": "A", "u_d": "V", "u_q": "V"}
OUTPUTS = {"u_d": "u_d", "u_q": "u_q"}
UPDATES = dict(zip(STATES, ("u_d", "u_q", "e_d", "e_q"), strict=True))
SCOPE = [
    "Fixed speed, Eq10 feedback only, no author ESO.",
    "Issue-angle stationary hold and one whole sample computation delay.",
]


def _derived_gains():
    """Source complex coefficients independently simplified into trig products.

    g=K exp(j*2theta), h=-g*exp(-RT/L-jtheta)=-K exp(-RT/L)*exp(jtheta).
    Unlike the original generating function, no complex exponential product.
    """
    theta = RPM / 60 * math.tau * PERIOD
    k = FACTOR * math.pi * L
    rho = math.exp(-R * PERIOD / L)
    return (
        complex(k * math.cos(2 * theta), k * math.sin(2 * theta)),
        complex(-k * rho * math.cos(theta), -k * rho * math.sin(theta)),
    )


def _fixed_coefficients():
    gr, gi, hr, hi = (PARAMETERS[name]["value"] for name in ("gr", "gi", "hr", "hi"))
    # Independent exact rational coefficient rows for ordered eight input/old
    # state coordinates; the existing affine helper has unused trailing zeros.
    return {
        "e_d": (-1, 0, 1, 0, 0, 0, 0, 0),
        "e_q": (0, -1, 0, 1, 0, 0, 0, 0),
        "u_d": (-gr, gi, gr, -gi, 1, 0, hr, -hi),
        "u_q": (-gi, -gr, gi, gr, 0, 1, hi, hr),
    }


def _check(spec, source):
    if (
        source["source_kind"] != "transcription"
        or source["source_sha256"] != SOURCE
        or source["citation"] != DOI
        or document_hash(source) != SOURCE_MANIFEST
        or spec["id"] != MODEL_ID
        or spec["period_s"] != PERIOD
        or spec["assumptions"] != SCOPE
    ):
        raise ValueError("wrong Zhang source, fixed operating point, sample clock or assumptions")
    if (
        spec["inputs"] != dict.fromkeys(INPUTS, "A")
        or spec["states"] != {k: dict(unit=v, initial=0) for k, v in STATES.items()}
        or spec["outputs"] != OUTPUTS
        or spec["updates"] != UPDATES
        or {e["name"]: e["unit"] for e in spec["equations"]} != EQUATIONS
    ):
        raise ValueError("wrong Zhang ports, simultaneous old-state mapping or units")
    if spec["parameters"] != PARAMETERS:
        raise ValueError("unreviewed Zhang gain point")
    g, h = _derived_gains()
    gain_error = max(
        abs(g - complex(PARAMETERS["gr"]["value"], PARAMETERS["gi"]["value"])),
        abs(h - complex(PARAMETERS["hr"]["value"], PARAMETERS["hi"]["value"])),
    )
    if not math.isfinite(gain_error) or gain_error > 1e-12:
        raise ValueError(
            "fixed Zhang coefficients differ from independent trigonometric derivation"
        )
    env = {name: _basis(i) for i, name in enumerate((*INPUTS, *STATES))}
    env.update({k: _constant(v["value"]) for k, v in PARAMETERS.items()})
    source_lines = source["pages"][0]["text"].splitlines()
    excerpts = validate_anchors(source, [e["anchor"] for e in spec["equations"]])
    for equation, excerpt in zip(spec["equations"], excerpts, strict=True):
        name = equation["name"]
        if excerpt != f"{name} = {equation['expr']}" or excerpt not in source_lines:
            raise ValueError("wrong Zhang source equation anchor")
        actual = _affine(ast.parse(equation["expr"], mode="eval").body, env)
        expected = [_constant(v)[0] for v in _fixed_coefficients()[name]]
        if actual[0] or list(actual[1:9]) != expected or any(actual[9:]):
            raise ValueError("Zhang independent affine coefficient mismatch: " + name)
        env[name] = actual
    return g, h, gain_error


def _reference(sample, state, g, h):
    error = complex(sample["r_d"] - sample["i_d"], sample["r_q"] - sample["i_q"])
    old_error = complex(state["old_e_d"], state["old_e_q"])
    old_voltage = complex(state["old_u_d"], state["old_u_q"])
    issued_feedback = old_voltage + g * error + h * old_error
    return dict(e_d=error.real, e_q=error.imag, u_d=issued_feedback.real, u_q=issued_feedback.imag)


def _delta(actual, expected):
    delta = abs(actual - expected)
    if not math.isfinite(delta) or delta > 1e-10:
        raise ValueError("Zhang generated recurrence differs from independent complex reference")
    return float(delta)


def confirm(document, source):
    """Return common algorithm-confirmation/1 report, witnesses, columns, rows.

    Only the fixed nominal Eq10 feedback recurrence is reviewed here.
    Neither physical stationarity/delay, ESO, compensation, voltage limits,
    closed-loop stability nor original-paper/hardware reproduction follows.
    """
    if not isinstance(document, dict) or "specification" not in document:
        raise ValueError("missing generated Zhang algorithm specification")
    spec = document["specification"]
    if document_hash(document) != document_hash(generate_algorithm(spec, source)):
        raise ValueError("generated Zhang controller differs from verified compilation")
    g, h, gain_error = _check(spec, source)
    model = compile_model(spec, source)
    vectors = [[0.0] * 8]
    for index in range(8):
        for sign in (-1, 1):
            vector = [0.0] * 8
            vector[index] = float(sign)
            vectors.append(vector)
    vectors.extend([[(i * 7 + k * 3) % 13 / 4 - 1.5 for i in range(8)] for k in range(12)])
    errors = {"A": 0.0, "V": 0.0}
    witnesses = []
    for vector in vectors:
        sample = dict(zip(INPUTS, vector[:4], strict=True))
        state = dict(zip(STATES, vector[4:], strict=True))
        old = state.copy()
        actual = model.step(sample, state)
        expected = _reference(sample, old, g, h)
        if state != old:
            raise ValueError("Zhang model mutates old state")
        row = sample | old
        for name, unit in EQUATIONS.items():
            got = actual["signals"][name]
            errors[unit] = max(errors[unit], _delta(got, expected[name]))
            row[name], row["reference_" + name] = got, expected[name]
        for port, name in OUTPUTS.items():
            if actual["outputs"][port] != actual["signals"][name]:
                raise ValueError("Zhang feedback output mapping differs")
        for key, name in UPDATES.items():
            if actual["state"][key] != actual["signals"][name]:
                raise ValueError("Zhang simultaneous state mapping differs")
        witnesses.append(row)

    sequence = {
        "inputs": [
            {key: ((k * 11 + i * 7) % 19 - 9) / 4 for i, key in enumerate(INPUTS)}
            for k in range(120)
        ]
    }
    columns, rows, receipt = run_generated(document, source, sequence)
    old = dict.fromkeys(STATES, 0.0)
    sequential = {"A": 0.0, "V": 0.0}
    for k, (sample, row) in enumerate(zip(sequence["inputs"], rows, strict=True)):
        observed = dict(zip(columns, row, strict=True))
        if observed["tick"] != k or observed["time_s"] != k * PERIOD:
            raise ValueError("Zhang controller sequence clock differs")
        expected = _reference(sample, old, g, h)
        for name, unit in EQUATIONS.items():
            sequential[unit] = max(
                sequential[unit], _delta(observed["equation." + name], expected[name])
            )
        for port, name in OUTPUTS.items():
            sequential["V"] = max(
                sequential["V"], _delta(observed["output." + port], expected[name])
            )
        for key, name in UPDATES.items():
            unit = STATES[key]
            sequential[unit] = max(
                sequential[unit],
                _delta(observed["state_before." + key], old[key]),
                _delta(observed["state_after." + key], expected[name]),
            )
        old = {key: expected[name] for key, name in UPDATES.items()}
    report = dict(
        schema="oeal.algorithm-confirmation/1",
        profile=PROFILE,
        model_sha256=document_hash(document),
        source_manifest_sha256=document_hash(source),
        source_sha256=SOURCE,
        verifier_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        compiler_sha256=hashlib.sha256(
            Path(__file__).with_name("algorithm_model.py").read_bytes()
        ).hexdigest(),
        input_sequence_sha256=document_hash(sequence),
        source_kind="reviewed_transcription_not_original_pdf",
        reviewed_pdf_sha256=REVIEWED_PDF,
        source_pdf_reverified_by_this_profile=False,
        equations="Eq. 10 feedback recurrence; fixed 12000 rpm, gain 500*pi*L, Lhat=L",
        model_confirmation="confirmed_scoped_recurrence",
        scope=dict(
            assumptions=SCOPE,
            rpm=RPM,
            pole_pairs=1,
            electrical_rad_s=RPM / 60 * math.tau,
            period_s=PERIOD,
            resistance_ohm=R,
            inductance_h=L,
            inductance_estimate_h=L,
            feedback_gain_factor=FACTOR,
            plant="none; controller-only",
            physical_hold_and_delay="assumptions only; not confirmed by this profile",
            author_eso_verified=False,
            fixture_feedforward_verified=False,
        ),
        checks=dict(
            exact_affine=True,
            independent_gain_max_error_v_per_a=gain_error,
            arbitrary_states=len(vectors),
            arbitrary_state_max_error_by_unit=errors,
            sequential_ticks=len(rows),
            sequential_max_error_by_unit=sequential,
            lean="not_executed; exact affine arithmetic is not a Lean theorem",
        ),
        closed_loop_admission="blocked_experimental_binding_only",
        scientific_acceptance="not_evaluated",
        existing_replay_receipt=receipt,
    )
    return report, witnesses, columns, rows

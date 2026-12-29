"""Fixed 2 kHz Eq. 24 controller check. No custom callback or plant admission."""

import ast
import hashlib
from pathlib import Path

import numpy as np

from oeal.algorithm_model import compile_model
from oeal.ir import document_hash
from oeal.paper_confirmation import _affine, _basis, _constant
from oeal.paper_pipeline import generate_algorithm, run_generated
from oeal.paper_source import validate_anchors

PROFILE = "hinkkanen-syrm-eq24"
SOURCE = "db93b60b9c6fe358ef5c7179306bfffb79c4bde50e99acf7792d527e7b0f08f6"
# Row-major SI Kt, Ki, K1, K2 at the single reviewed operating point. Equation
# branches checked with benchmarks.hinkkanen_reference (stationary flux DOP853).
# Appendix branches are a separate conversion of the printed rounded p.u. values.
GAINS = {
    "hinkkanen_d2": (
        (23.00113188376, -1.1210281177, 7.47352078468, 3.45016978256),
        (2.87256997844, -1.91851688312, 12.60356776197, 0.51700437212),
        (53.24919342054, 2.8185782292, -18.22267505928, 7.72523125382),
        (0.53668897347, 0.17210068015, -0.16668528994, 0.52923532828),
    ),
    "hinkkanen_d4": (
        (19.9249738737, -2.1993792865, 14.5769836719, 3.04814719437),
        (2.03957020308, -2.20819452597, 14.51769689491, 0.40529074915),
        (46.2238776811, -0.07703533292, 0.8088683901, 6.8350173939),
        (0.48593911562, 0.15716808646, -0.15252107639, 0.4795763925),
    ),
    "hinkkanen_d2_printed": (
        (19.90107753694, -2.1637598153, 14.45722322455, 2.9906743944),
        (-1.18524423004, -2.01215880914, 13.09281416904, -0.09647336756),
        (57.22248887354, 0.28942010268, -0.8820422177, 8.35183724888),
        (0.534, 0.174, -0.165, 0.532),
    ),
    "hinkkanen_d4_printed": (
        (19.92864135625, -2.20510554426, 14.58126041142, 3.04580203301),
        (2.03972262844, -2.20510554426, 14.51235086316, 0.3996753799),
        (46.2383068812, -0.08269145791, 0.81313266945, 6.83582718721),
        (0.486, 0.157, -0.153, 0.48),
    ),
}
INPUTS = ("r_d", "r_q", "i_d", "i_q")
STATES = {"x_d": "A", "x_q": "A", "held_d": "V", "held_q": "V"}
UPDATES = dict(zip(STATES, ("next_d", "next_q", "cmd_d", "cmd_q"), strict=True))
SCOPE = [
    "Table I SyRM, 200 Hz electrical, 2 kHz sampling, 100 Hz design bandwidth.",
    "Eq. 24 old sum, one aligned command delay, stationary hold, no saturation.",
]
TABLE_SCOPE = [*SCOPE, "Rounded Appendix B gains, nominal diagnostic only."]


def _check(spec, source):
    name = spec["id"]
    if (
        source["source_kind"] != "transcription"
        or source["source_sha256"] != SOURCE
        or name not in GAINS
        or spec["period_s"] != 0.0005
        or spec["assumptions"] != (TABLE_SCOPE if name.endswith("_printed") else SCOPE)
    ):
        raise ValueError("wrong Hinkkanen source, design, clock or scope")
    if (
        spec["inputs"] != dict.fromkeys(INPUTS, "A")
        or spec["outputs"] != {"cmd_d": "cmd_d", "cmd_q": "cmd_q"}
        or spec["updates"] != UPDATES
        or spec["states"] != {k: dict(unit=u, initial=0) for k, u in STATES.items()}
    ):
        raise ValueError("wrong sample ports or state epochs")
    expected = {
        f"{gain}_{suffix}": dict(unit="1" if gain == "k2" else "V/A", value=value)
        for gain, matrix in zip(("kt", "ki", "k1", "k2"), GAINS[name], strict=True)
        for suffix, value in zip(("dd", "dq", "qd", "qq"), matrix, strict=True)
    }
    eqs = spec["equations"]
    if spec["parameters"] != expected or {e["name"]: e["unit"] for e in eqs} != dict(
        zip(UPDATES.values(), STATES.values(), strict=True)
    ):
        raise ValueError("wrong fixed gains or equation units")
    excerpts = validate_anchors(source, [e["anchor"] for e in eqs])
    # Compare each constant and all eight independent input/old-state coefficients.
    env = {key: _basis(i) for i, key in enumerate((*INPUTS, *STATES))}
    env.update({key: _constant(p["value"]) for key, p in expected.items()})
    source_lines = source["pages"][0]["text"].splitlines()
    for eq, excerpt in zip(eqs, excerpts, strict=True):
        label = eq["name"]
        if excerpt != f"{label} = {eq['expr']}" or excerpt not in source_lines:
            raise ValueError("wrong equation anchor")
        actual = _affine(ast.parse(eq["expr"], mode="eval").body, env)
        row = int(label.endswith("_q"))
        if label.startswith("next"):
            weights = [int(i == row) - int(i == row + 2) + int(i == row + 4) for i in range(8)]
        else:
            kt, ki, k1, k2 = (v[2 * row : 2 * row + 2] for v in GAINS[name])
            weights = [*kt, -k1[0], -k1[1], *ki, -k2[0], -k2[1]]
        coeffs = [_constant(v)[0] for v in weights]
        if actual[0] or list(actual[1:9]) != coeffs or any(actual[9:]):
            raise ValueError(f"independent coefficient mismatch for {label}")


def confirm(document, source):
    if not isinstance(document, dict) or "specification" not in document:
        raise ValueError("missing generated model specification")
    spec = document["specification"]
    if document_hash(document) != document_hash(generate_algorithm(spec, source)):
        raise ValueError("generated controller differs from compilation")
    _check(spec, source)
    model = compile_model(spec, source)
    kt, ki, k1, k2 = np.array(GAINS[spec["id"]]).reshape(4, 2, 2)
    witnesses = []
    maximum = 0.0
    probes = np.vstack([np.eye(8), -np.eye(8), np.arange(96).reshape(12, 8) % 13 - 6])
    for probe in probes:
        sample = dict(zip(INPUTS, probe[:4].tolist(), strict=True))
        state = dict(zip(STATES, probe[4:].tolist(), strict=True))
        old = state.copy()
        actual = model.step(sample, state)
        r, i, x, u = probe.reshape(4, 2)
        target = np.r_[x + (r - i), kt @ r + ki @ x - k1 @ i - k2 @ u]
        row = sample | old
        for j, (key, signal) in enumerate(UPDATES.items()):
            got = actual["signals"][signal]
            if (
                state != old
                or actual["state"][key] != got
                or (signal in actual["outputs"] and actual["outputs"][signal] != got)
            ):
                raise ValueError("wrong state or command mapping")
            maximum = max(maximum, abs(got - float(target[j])))
            row[signal], row["expected_" + signal] = got, float(target[j])
        witnesses.append(row)
    if maximum > 1e-10:
        raise ValueError("controller differs from independent matrix reference")
    # Independently propagate the old-state recurrence over a nonzero sequence.
    sequence = {
        "inputs": [
            {key: ((k * 11 + j * 7) % 19 - 9) / 4 for j, key in enumerate(INPUTS)}
            for k in range(120)
        ]
    }
    columns, rows, replay = run_generated(document, source, sequence)
    x, u = np.zeros(2), np.zeros(2)
    sequential_error = 0.0
    for sample, row in zip(sequence["inputs"], rows, strict=True):
        values = dict(zip(columns, row, strict=True))
        r, i = np.array([sample[key] for key in INPUTS]).reshape(2, 2)
        new_x, new_u = x + r - i, kt @ r + ki @ x - k1 @ i - k2 @ u
        expected = {
            **dict(zip(STATES, np.r_[x, u], strict=True)),
            **dict(zip(UPDATES.values(), np.r_[new_x, new_u], strict=True)),
        }
        for state, output in UPDATES.items():
            sequential_error = max(
                sequential_error,
                abs(values["state_before." + state] - expected[state]),
                abs(values["equation." + output] - expected[output]),
                abs(values["state_after." + state] - expected[output]),
            )
            if output in spec["outputs"]:
                sequential_error = max(
                    sequential_error, abs(values["output." + output] - expected[output])
                )
        x, u = new_x, new_u
    if sequential_error > 1e-10:
        raise ValueError("wrong controller sequence")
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
        equations="Eq. 24 at the fixed Table I operating point of Section VI-B",
        model_confirmation="confirmed_scoped_recurrence",
        scope=spec["assumptions"],
        checks=dict(
            exact_affine=True,
            arbitrary_states=len(probes),
            max_abs_error=maximum,
            sequential_ticks=len(rows),
            sequential_max_abs_error=float(sequential_error),
            lean="not_executed",
        ),
        gain_scope=(
            "Printed diagnostic only."
            if spec["id"].endswith("_printed")
            else "Equation-derived gains. Design 2 differs from printed Appendix B."
        ),
        closed_loop_admission="blocked_experimental_binding_only",
        scientific_acceptance="not_evaluated",
        existing_replay_receipt=replay,
    )
    return report, witnesses, columns, rows

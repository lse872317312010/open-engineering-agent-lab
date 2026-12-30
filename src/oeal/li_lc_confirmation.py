"""Fixed Li LC ZOH-predictive ADRC recurrence confirmation, not native plant admission."""

import ast
import hashlib
import math
from pathlib import Path

import numpy as np

from oeal.algorithm_model import compile_model
from oeal.ir import document_hash
from oeal.paper_confirmation import _add, _affine, _basis, _constant, _scale, _sub
from oeal.paper_pipeline import generate_algorithm, run_generated
from oeal.paper_source import validate_anchors

PROFILE = "li-lc-zoh-predictive-fixed-recurrence"
DOI = "10.3390/en18112894"
SOURCE = "1596354befef348f480d4d7544f566d553b0ad307210bdce6ff6e19a9f9849dc"
SOURCE_MANIFEST = "87396ef69e42ef29827baafb9d83df1198403bfc240f132031c1dd33e4425d00"
REVIEWED_PDF = "e68b71e3c2a7ef31fc53218224732f0bae849f7b390110c3ebf0b4bd565bb06c"
PARAMETER_SHA = "90fd072864345ed936dd935d8ac932deb5f469e4b2b2932cfcf9a9de9bef4797"
MODEL_ID, PERIOD = "li-lc-table_zp", 1e-4
LF, LS, CF, RF, RS = 0.0022, 0.0065, 0.000011, 0.5, 1.0
HZ = (500, 1500, 1000)
SCOPE = [
    "Table 3, T=100 us, method zp. Scaled derivatives in A.",
    "Printed Eq4.",
    "Duplicate q law on d. Sensor and ESO test ports are host inputs. See case protocol.",
    "Current form stores the pre-correction prior. Predictive form stores xhat.",
]


def _keys(axis):
    inputs = ("ref" + axis, "out" + axis, "up" + axis)
    x = tuple(f"x{axis}{i}" for i in range(4))
    v = tuple(f"v{axis}{i}" for i in range(3))
    return inputs, x, v


INPUTS = {key: unit for ax in "dq" for key, unit in zip(_keys(ax)[0], ("A", "A", "V"), strict=True)}
STATES = {key: "A" for ax in "dq" for key in (*_keys(ax)[1], *_keys(ax)[2])}
UPDATES = {key: "n" + key for key in STATES}
OUTPUTS = {f"uc{ax}": f"uc{ax}" for ax in "dq"}
EQUATIONS = {}
TAGS = {}
for _ax in "dq":
    _xs, _vs = _keys(_ax)[1:]
    for _name in ("err" + _ax, *("n" + k for k in _xs)):
        EQUATIONS[_name], TAGS[_name] = "A", "Predictive Eq22"
    for _name in ("n" + k for k in _vs):
        EQUATIONS[_name], TAGS[_name] = "A", "Tracking Eqs13,31-33"
    EQUATIONS["uc" + _ax], TAGS["uc" + _ax] = "V", "Lead Eq23"


def _zoh_series(a, b):
    """Independent fixed small-matrix Taylor ZOH, no original SciPy expm or new solver."""
    n = len(b)
    aug = np.zeros((n + 1, n + 1))
    aug[:n, :n], aug[:n, n] = a, b
    acc = np.eye(n + 1)
    term = np.eye(n + 1)
    for k in range(1, 81):
        term = term @ aug / k
        acc += term
    tail = float(np.max(np.abs(term)))
    if not np.isfinite(acc).all() or tail > 1e-30:
        raise ValueError("independent LC ZOH series did not converge in reviewed fixed scope")
    return acc[:n, :n], acc[:n, n], tail


def _characteristic(a):
    """Faddeev-LeVerrier coefficients and adjugate coefficient matrices."""
    n = len(a)
    identity = np.eye(n)
    previous = identity
    coeff, adj = [], []
    for k in range(1, n + 1):
        adj.append(previous)
        c = -float(np.trace(a @ previous)) / k
        coeff.append(c)
        previous = a @ previous + c * identity
    return np.array(coeff), adj


def _derive():
    """Printed Eq4 + scaled Eq5/7/8-9/20/22-25/31 derivation.

    ZOH Taylor series and characteristic-coefficient matching differ from
    the original block expm and dual Ackermann placement implementation.
    """
    denominator = CF * LF * LS
    a0 = (RF + RS) / denominator
    a1 = (LF + LS) / denominator
    a2 = RF / LF + RS / LS
    beta = PERIOD**3 / denominator
    wc, wo, wt = (math.tau * x * PERIOD for x in HZ)
    a = np.array(
        [
            [0.0, 1, 0, 0],
            [0, 0, 1, 0],
            [0, 0, 0, 1],
            [0, -a0 * PERIOD**3, -a1 * PERIOD**2, -a2 * PERIOD],
        ]
    )
    at = np.array([[0.0, 1, 0], [0, 0, 1], [-(wt**3), -3 * wt**2, -3 * wt]])
    phi, gamma, tail_p = _zoh_series(a, [0, 0, beta, -a2 * PERIOD * beta])
    td, feed, tail_t = _zoh_series(at, [0, 0, wt**3])
    coeff, adj = _characteristic(phi)
    c = np.eye(4)[0]
    matrix = np.array([c @ v for v in adj])
    pole = math.exp(-wo)
    target = np.array([-4 * pole, 6 * pole * pole, -4 * pole**3, pole**4])
    gain = np.linalg.solve(matrix, target - coeff)
    residual = np.max(abs(_characteristic(phi - np.outer(gain, c))[0] - target))
    if not np.isfinite(residual) or residual > 1e-10:
        raise ValueError("LC observer characteristic coefficient mismatch")
    kx = np.array([wc**3, 3 * wc**2, 3 * wc, 1.0]) / beta
    return (phi, gamma, gain, td, feed, kx), dict(
        observer_polynomial_max_coefficient_error=float(residual),
        independent_zoh_last_term_max=max(tail_p, tail_t),
        observer_coefficient_system_condition=float(np.linalg.cond(matrix)),
    )


def _parameters(spec):
    p = spec["parameters"]
    expected = {}
    for name, n in (("P", 4), ("F", 3)):
        expected.update({f"{name}{i}{j}": "1" for i in range(n) for j in range(n)})
    for name, n, unit in (("G", 4, "A/V"), ("L", 4, "1"), ("B", 3, "1"), ("K", 4, "V/A")):
        expected.update({f"{name}{i}": unit for i in range(n)})
    if (
        set(p) != expected.keys()
        or any(p[k]["unit"] != v for k, v in expected.items())
        or document_hash(p) != PARAMETER_SHA
    ):
        raise ValueError("unreviewed LC fixed matrix or dimensional parameters")

    def matrix(name, n):
        return np.array([[p[f"{name}{i}{j}"]["value"] for j in range(n)] for i in range(n)])

    def vector(name, n):
        return np.array([p[f"{name}{i}"]["value"] for i in range(n)])

    return (
        matrix("P", 4),
        vector("G", 4),
        vector("L", 4),
        matrix("F", 3),
        vector("B", 3),
        vector("K", 4),
    )


def _weighted(vectors, weights):
    total = _constant(0)
    for vector, weight in zip(vectors, weights, strict=True):
        total = _add(total, _scale(vector, _constant(float(weight))[0]))
    return total


def _rational_axis(axis, eqs, params, matrices):
    # The existing affine checker has ten independent-coordinate slots.
    # Each axis has exactly 3 input + 7 old state slots, so the entire
    # local linear map fits. The OTHER axis is deliberately not in the
    # environment: even canceled cross-axis references or products fail.
    inputs, x, v = _keys(axis)
    env = {name: _basis(i) for i, name in enumerate((*inputs, *x, *v))}
    env.update({k: _constant(value["value"]) for k, value in params.items()})
    r, y, u = [env[name] for name in inputs]
    old_x, old_v = [env[k] for k in x], [env[k] for k in v]
    phi, gamma, gain, td, feed, kx = matrices
    err = _sub(y, old_x[0])
    nx = [_weighted((*old_x, u, err), (*phi[i], gamma[i], gain[i])) for i in range(4)]
    nv = [_weighted((*old_v, r), (*td[i], feed[i])) for i in range(3)]
    cmd = _sub(_weighted(nv, kx[:3]), _weighted(nx, kx))
    expected = dict(
        zip(
            ("err" + axis, *("n" + k for k in x), *("n" + k for k in v), "uc" + axis),
            (err, *nx, *nv, cmd),
            strict=True,
        )
    )
    for name, target in expected.items():
        try:
            got = _affine(ast.parse(eqs[name]["expr"], mode="eval").body, env)
        except KeyError as exc:
            raise ValueError("LC cross-axis or unknown old-state dependency") from exc
        if got != target:
            raise ValueError("LC independent exact affine coefficient mismatch: " + name)
        env[name] = got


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
        raise ValueError("wrong LC source, operating point, sample clock or assumptions")
    eqs = {e["name"]: e for e in spec["equations"]}
    if (
        spec["inputs"] != INPUTS
        or spec["states"] != {k: dict(unit=v, initial=0.0) for k, v in STATES.items()}
        or spec["outputs"] != OUTPUTS
        or spec["updates"] != UPDATES
        or {k: e["unit"] for k, e in eqs.items()} != EQUATIONS
        or len(eqs) != len(spec["equations"])
    ):
        raise ValueError("wrong LC ports, units or simultaneous old/new-state mapping")
    matrices = _parameters(spec)
    source_lines = source["pages"][0]["text"].splitlines()
    excerpts = validate_anchors(source, [e["anchor"] for e in spec["equations"]])
    for equation, excerpt in zip(spec["equations"], excerpts, strict=True):
        tag = TAGS[equation["name"]]
        if not excerpt.startswith(tag) or excerpt not in source_lines:
            raise ValueError("wrong LC source equation anchor")
    for axis in "dq":
        _rational_axis(axis, eqs, spec["parameters"], matrices)
    reference, checks = _derive()
    difference = max(float(np.max(abs(a - b))) for a, b in zip(matrices, reference, strict=True))
    if not math.isfinite(difference) or difference > 1e-11:
        raise ValueError("LC fixed matrices differ from independent derivation")
    return reference, checks | {"independent_matrix_max_abs_error": difference}


def _reference(sample, old, matrices):
    phi, gamma, gain, td, feed, kx = matrices
    result = {}
    for axis in "dq":
        inputs, x, v = _keys(axis)
        r, y, u = (sample[k] for k in inputs)
        ox, ov = np.array([old[k] for k in x]), np.array([old[k] for k in v])
        error = y - ox[0]
        nx = phi @ ox + gamma * u + gain * error
        nv = td @ ov + feed * r
        cmd = float(kx[:3] @ nv - kx @ nx)
        result.update(
            dict(
                zip(
                    ("err" + axis, *("n" + k for k in x), *("n" + k for k in v), "uc" + axis),
                    (error, *nx.tolist(), *nv.tolist(), cmd),
                    strict=True,
                )
            )
        )
    return result


def _delta(actual, expected, unit):
    error = abs(actual - expected)
    if not math.isfinite(error) or error > (1e-9 if unit == "V" else 1e-10):
        raise ValueError("LC recurrence differs from independent source matrix reference")
    return float(error)


def confirm(document, source):
    """Common algorithm-confirmation tuple for the one fixed predictive controller."""
    if not isinstance(document, dict) or "specification" not in document:
        raise ValueError("missing generated LC algorithm specification")
    spec = document["specification"]
    if document_hash(document) != document_hash(generate_algorithm(spec, source)):
        raise ValueError("generated LC model differs from verified compilation")
    matrices, derived = _check(spec, source)
    model = compile_model(spec, source)
    n = len(INPUTS) + len(STATES)
    vectors = [[0.0] * n]
    for i in range(n):
        for sign in (-1, 1):
            row = [0.0] * n
            row[i] = sign * 0.25
            vectors.append(row)
    vectors.extend([[(i * 7 + k * 3) % 13 / 20 - 0.3 for i in range(n)] for k in range(12)])
    errors = {"A": 0.0, "V": 0.0}
    witnesses = []
    for vector in vectors:
        sample = dict(zip(INPUTS, vector[: len(INPUTS)], strict=True))
        old = dict(zip(STATES, vector[len(INPUTS) :], strict=True))
        preserved = old.copy()
        actual = model.step(sample, old)
        expected = _reference(sample, preserved, matrices)
        if old != preserved:
            raise ValueError("LC controller mutates old state")
        witness = sample | preserved
        for name, unit in EQUATIONS.items():
            got = actual["signals"][name]
            errors[unit] = max(errors[unit], _delta(got, expected[name], unit))
            witness[name], witness["reference_" + name] = got, expected[name]
        for key, name in UPDATES.items():
            if actual["state"][key] != actual["signals"][name]:
                raise ValueError("LC simultaneous state update mapping differs")
        for key, name in OUTPUTS.items():
            if actual["outputs"][key] != actual["signals"][name]:
                raise ValueError("LC predictive command mapping differs")
        witnesses.append(witness)
    sequence = {
        "inputs": [
            {key: ((k * 11 + i * 7) % 19 - 9) / 20 for i, key in enumerate(INPUTS)}
            for k in range(120)
        ]
    }
    columns, rows, receipt = run_generated(document, source, sequence)
    old = dict.fromkeys(STATES, 0.0)
    sequential = {"A": 0.0, "V": 0.0}
    for k, (sample, row) in enumerate(zip(sequence["inputs"], rows, strict=True)):
        obs = dict(zip(columns, row, strict=True))
        if obs["tick"] != k or obs["time_s"] != k * PERIOD:
            raise ValueError("LC controller sequence clock differs")
        exp = _reference(sample, old, matrices)
        for name, unit in EQUATIONS.items():
            sequential[unit] = max(
                sequential[unit], _delta(obs["equation." + name], exp[name], unit)
            )
        for key, name in UPDATES.items():
            sequential["A"] = max(
                sequential["A"],
                _delta(obs["state_before." + key], old[key], "A"),
                _delta(obs["state_after." + key], exp[name], "A"),
            )
        for key, name in OUTPUTS.items():
            sequential["V"] = max(sequential["V"], _delta(obs["output." + key], exp[name], "V"))
        old = {key: exp[name] for key, name in UPDATES.items()}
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
        equations="Printed Eq4, scaled Eq5/7/8-9/20/22-25/31, ZOH predictive Table2/3",
        model_confirmation="confirmed_scoped_recurrence",
        scope=dict(
            assumptions=SCOPE,
            period_s=PERIOD,
            bandwidth_hz=list(HZ),
            plant="none; controller-only predictive observer/TD/SEF",
            printed_eq4_resistance_product_omission_retained=True,
            physical_a1_increment_per_s2=RF * RS / (LF * LS),
            duplicated_q_law_on_d=True,
            external_sensor_voltage_epoch_verified=False,
            physical_hold_delay_verified=False,
            author_firmware_verified=False,
        ),
        checks=dict(
            exact_affine=True,
            covered_equations=len(EQUATIONS),
            axis_independent_coordinates=10,
            cross_axis_dependencies_rejected=True,
            arbitrary_states=len(vectors),
            arbitrary_state_max_error_by_unit=errors,
            sequential_ticks=len(rows),
            sequential_max_error_by_unit=sequential,
            lean="not_executed; exact affine arithmetic is not a Lean theorem",
            **derived,
        ),
        closed_loop_admission="blocked_experimental_binding_only",
        scientific_acceptance="not_evaluated",
        existing_replay_receipt=receipt,
    )
    return report, witnesses, columns, rows

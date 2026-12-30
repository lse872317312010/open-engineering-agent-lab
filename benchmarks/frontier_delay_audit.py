"""Isolated local equations for three current-loop audits. No registry or admission."""

import argparse
import cmath
import hashlib
import math
from pathlib import Path

import numpy as np

from oeal.algorithm_model import compile_model
from oeal.models import MotorParameters, PMSMInput, PMSMState, state_derivative
from oeal.multiphysics import rk4
from oeal.paper_pipeline import _write_json, generate_algorithm, write_manifest
from oeal.paper_source import ingest_source, verify_source

NOTES = Path(__file__).resolve().parents[1] / "research/paper-intake/frontier_delay"
DOI = {
    "lo": "10.2528/PIERB26011701",
    "st": "10.3390/electronics14224542",
    "po": "10.48550/arXiv.2608.14937",
}
SHA = {
    "lo": "73fee00fb58e84da847bfa49826cf095079ebca317c9febad3a2454651e817e0",
    "st": "f67edf9a55287c60fcbd737641ec8d53d0069d44b4b4a38ab9bbd6ef2090bc13",
    "po": "517b16859f310cf5604e1985644f1bf80fd61b92b6e5dcefd2bd8878cb64afbe",
}
H = {"lo": 1e-4, "st": 1e-4, "po": 5e-5}
# ST inertia placeholder is unused in the imposed-speed electrical projection.
# Pozo kt is interpreted solely as the coefficient of electrical omega in Eq. 4.
MOTORS = {
    "lo": MotorParameters(1.02, 0.00059, 0.00059, 0.0083, 4, 1.85e-5),
    "st": MotorParameters(1.6, 0.009, 0.009, 0.006, 4, 1.0),
    "po1": MotorParameters(0.1265, 3.21e-5, 3.21e-5, 0.0281, 2, 2.38e-5),
    "po2": MotorParameters(0.0755, 5.95e-5, 5.95e-5, 0.031, 10, 1.34e-5),
}
REJECT = {
    "st-end": "addition/subtraction dimensions differ",
    "po-twice": "twice: expression unit differs from declared unit",
}


def units(names, unit):
    return dict.fromkeys(names.split(), unit)


ST_INPUT = dict(u="V", alpha="A/(V*s)", twist="A/s", slope="A/s**2")
# Inputs, states, equations with SI dimensions, simultaneous updates, interpretation.
LAYOUT = {
    "lo-delay": (
        units("yd yq rd rq", "A")
        | units("ud uq", "V")
        | {"b": "A/V"}
        | units("add adq aqd aqq gdd gdq gqd gqq pole", "1"),
        units("pd pq", "A"),
        units("cd cq nd nq", "A") | units("vd vq", "V"),
        dict(pd="nd", pq="nq"),
        "Eqs 5 and 32, held reference, externally selected G.",
    ),
    "st-euler": (
        ST_INPUT | {"r": "A"},
        dict(ip="A", fp="A/s"),
        dict(fn="A/s", ie="A", ve="V"),
        dict(ip="ie", fp="fn"),
        "Eq 11 Euler plus Eq 8, fixed positive gain hypothesis.",
    ),
    "st-semi": (
        ST_INPUT | {"r": "A"},
        dict(ip="A", fp="A/s"),
        dict(fn="A/s", isemi="A", vs="V"),
        dict(ip="isemi", fp="fn"),
        "Updated estimate in Eq 14 instead of error, hypothesis.",
    ),
    "st-oracle": (
        ST_INPUT | units("err0 err1", "A/s"),
        dict(ip="A"),
        dict(fo="A/s", io="A"),
        dict(ip="io"),
        "Eq 14 given external true errors including k+1. Noncausal probe.",
    ),
    "st-direct": (
        dict(kalpha="A/(V*s)", sg="1"),
        {},
        dict(direct="A/(V*s)"),
        {},
        "Eq 16 direct only. Output may be nonpositive, not an admissible divisor.",
    ),
    "st-end": (
        dict(ip="A", fp="A/s", r="A", alpha="A/(V*s)"),
        {},
        dict(vbad="V"),
        {},
        "Negative test only, close Eq 15 bracket at end.",
    ),
    "po-delay": (
        units("ar ai rr ri", "1") | units("br bi", "A/V") | units("vd vq ed eq", "V"),
        units("id0 iq0", "A"),
        dict(ud="V", uq="V", nd="A", nq="A"),
        dict(id0="nd", iq0="nq"),
        "Eqs 19 and 20. Host selects EMF and angle convention.",
    ),
    "po-pi": (
        units("de qe", "A") | units("pr pi", "V/A") | units("zr zi", "1"),
        units("ld lq", "A") | units("pd pq", "V"),
        units("error_d error_q xd xq", "A") | units("fd fq", "V"),
        dict(ld="error_d", lq="error_q", pd="fd", pq="fq"),
        "Eq 23 filter. Complex gain and zero hypotheses supplied separately.",
    ),
    "po-twice": (
        dict(k="1", g="A/V"),
        {},
        dict(twice="V/A"),
        {},
        "Negative test only, substitute Eq 24 into Eq 23 for real normalized k.",
    ),
}


def source(key):
    return ingest_source(
        NOTES / f"{key}.md",
        citation=f"{DOI[key]} | local review note | " + ("v1" if key == "po" else "journal"),
        source_kind="transcription",
    )


def specification(name, manifest):
    key = name.split("-")[0]
    verify_source(manifest, NOTES / f"{key}.md")
    if manifest != source(key) or manifest["source_sha256"] != SHA[key]:
        raise ValueError("unexpected audit note or citation")
    ins, states, equations, updates, scope = LAYOUT[name]
    text = manifest["pages"][0]["text"]
    records = []
    for signal, unit in equations.items():
        prefix = f"    {signal} = "
        if text.count(prefix) != 1:
            raise ValueError("missing or ambiguous review equation")
        start = text.index(prefix) + 4
        line = text[start:].splitlines()[0]
        anchor = dict(
            page=1,
            start=start,
            end=start + len(line),
            sha256=hashlib.sha256(line.encode()).hexdigest(),
        )
        records.append(dict(name=signal, unit=unit, expr=line.split(" = ")[1], anchor=anchor))
    h = H[key]
    params = {"period_s": dict(unit="s", value=h)} if key == "st" else {}
    return dict(
        schema="oeal.algorithm-spec/1",
        id="audit-" + name,
        source_sha256=SHA[key],
        period_s=h,
        assumptions=[
            scope,
            "Local algebra only. Host inputs require separate physical validation.",
            "100 us for LO and ST, 50 us synthetic for Pozo v1. No paper acceptance.",
        ],
        inputs=ins.copy(),
        states={n: dict(unit=u, initial=0.0) for n, u in states.items()},
        parameters=params,
        equations=records,
        outputs={n: n for n in equations},
        updates=updates.copy(),
    )


def model(name):
    manifest = source(name.split("-")[0])
    return compile_model(specification(name, manifest), manifest)


def checked_step(name, compiled, values, state=None):
    """Guard divisors for this host only. The generic interpreter checks SI, not physics."""
    if compiled.description["id"] != "audit-" + name:
        raise ValueError("incorrect component")
    if name in ("lo-delay", "st-euler", "st-semi", "st-oracle"):
        value = values["b" if name == "lo-delay" else "alpha"]
        if type(value) not in (int, float) or not math.isfinite(value) or value <= 0:
            raise ValueError("physical coefficient must be finite and positive")
    if name == "st-direct" and (values["kalpha"] <= 0 or values["sg"] not in (-1, 0, 1)):
        raise ValueError("expected positive adaptation gain and a sign")
    return compiled.step(values, state)


def native(key, omega, current, voltage, *, hold, parts=8):
    """Fixed electrical speed (rad/s). Input dq voltage is at the start of this interval."""
    motor = MOTORS[key]
    period = H[key[:2]]
    if hold not in ("dq", "stationary") or type(parts) is not int or not 1 <= parts <= 128:
        raise ValueError("invalid hold or substep count")
    if not math.isfinite(omega) or not all(map(cmath.isfinite, [current, voltage])):
        raise ValueError("nonfinite electrical input")
    speed = omega / motor.pole_pairs

    def electrical(t, x):
        v = voltage * cmath.exp(-1j * omega * t) if hold == "stationary" else voltage
        y = state_derivative(
            PMSMState(*x, speed, speed * t),
            PMSMInput(v.real, v.imag),
            motor,
        )
        return np.array([y.id_a, y.iq_a])

    x = np.array([current.real, current.imag], dtype=float)
    for j in range(parts):
        x = rk4(electrical, j * period / parts, x, period / parts)
    return complex(*x)


def export(output):
    output.mkdir(parents=True, exist_ok=False)
    for key in DOI:
        write_manifest(output / f"{key}.source.json", source(key))
    rejected = {}
    for name in LAYOUT:
        manifest = source(name.split("-")[0])
        spec = specification(name, manifest)
        _write_json(output / f"{name}.spec.json", spec)
        try:
            document = generate_algorithm(spec, manifest)
        except ValueError as exc:
            if str(exc) != REJECT.get(name):
                raise
            rejected[name] = str(exc)
        else:
            if name in REJECT:
                raise ValueError("dimensionally invalid probe escaped")
            _write_json(output / f"{name}.model.json", document)
    _write_json(output / "rejected.json", rejected)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    export(parser.parse_args().output)

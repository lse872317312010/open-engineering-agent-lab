"""Separate He ZOH component candidate; never changes scientific admission."""

import argparse
import cmath
import hashlib
import math
from pathlib import Path

from oeal.agent_tools import record_ledger_object
from oeal.algorithm_model import compile_model
from oeal.model_view import _node, _param, _signal
from oeal.models.pmsm import MotorParameters, PMSMInput, PMSMState, state_derivative
from oeal.paper_pipeline import _write_json, generate_algorithm, run_generated
from oeal.paper_source import ingest_source
from oeal.studies import stream

SOURCE = Path(__file__).resolve().parents[1] / "examples/paper/he_zoh_candidate.md"
DOI = "10.3390/s26031072"
R, L, PSI, P, T = .64, .0055, .142, 4, .00025
MOTOR = MotorParameters(R, L, L, PSI, P, 1.)
CITATION = "He et al. Sensors 26(3), 1072; DOI " + DOI + "; independent corrected derivation"
DOMAIN = (
    "frozen SPMSM, fixed speed -4000..4000 rpm, stationary held voltage, "
    "no FFRLS/dead-time/closed-loop"
)
INPUTS = dict(id="A", iq="A", ud="V", uq="V", Ar="1", Ai="1", Br="A/V", Bi="A/V", Cr="A", Ci="A")


def specification(source):
    text = source["pages"][0]["text"]
    equations = []
    for name, prefix, expression in (
        ("dn", "Real-axis expansion:", "Ar*id-Ai*iq+Br*ud-Bi*uq+Cr"),
        ("qn", "Imaginary-axis expansion:", "Ar*iq+Ai*id+Br*uq+Bi*ud+Ci"),
    ):
        start = text.index(prefix)
        end = text.index("\n", start)
        equations.append(dict(
            name=name, unit="A", expr=expression,
            anchor=dict(page=1, start=start, end=end,
                        sha256=hashlib.sha256(text[start:end].encode()).hexdigest()),
        ))
    return dict(
        schema="oeal.algorithm-spec/1", id="he-zoh-corrected-component",
        source_sha256=source["source_sha256"], period_s=T,
        assumptions=[
            DOMAIN, "Coefficients computed by scoped host, not arbitrary trusted inputs; "
            "corrected equation, not paper-faithful",
        ],
        inputs=INPUTS.copy(), parameters={}, states={}, equations=equations,
        outputs={"id_next": "dn", "iq_next": "qn"}, updates={},
    )


def coefficients(w, h, printed=False):
    if not math.isfinite(w) or not abs(w) <= P * 4000 * math.tau / 60 or h not in (T, T / 2):
        raise ValueError("outside candidate coefficient domain")
    s = -R / L

    def integral(x):
        return (cmath.exp(complex(s, -x) * h) - 1) / complex(s, -x)

    a = cmath.exp(complex(s, -w) * h)
    b = integral(2 * w) / L if printed else -cmath.exp(-1j * w * h) * math.expm1(s * h) / R
    c = -1j * w * PSI / L * integral(w)
    return a, b, c


def sample(i, u, w, h):
    a, b, c = coefficients(w, h)
    return dict(
        id=i.real, iq=i.imag, ud=u.real, uq=u.imag, Ar=a.real, Ai=a.imag,
        Br=b.real, Bi=b.imag, Cr=c.real, Ci=c.imag,
    )


def step(model, i, u, w, h):
    out = model.step(sample(i, u, w, h), model.initial_state)["outputs"]
    return complex(out["id_next"], out["iq_next"])


def printed_step(i, u, w, h):
    """Eq. 4 with Eq. 5 coefficients, including the minus sign in c = -F e."""
    a, b, c = coefficients(w, h, True)
    return a * i + b * u + c


def native(i, u, w, steps=128):
    # Independent RK4 calls physical OEAL dq derivative; only the electrical
    # subsystem is advanced since rotor speed is a prescribed fixture.
    def f(t, x):
        v = u * cmath.exp(-1j * w * t)
        y = state_derivative(PMSMState(x.real, x.imag, w / P, w * t / P),
                             PMSMInput(v.real, v.imag), MOTOR)
        return complex(y.id_a, y.iq_a)

    dt = T / steps
    for k in range(steps):
        t = k * dt
        a = f(t, i)
        b = f(t + dt / 2, i + dt * a / 2)
        c = f(t + dt / 2, i + dt * b / 2)
        d = f(t + dt, i + dt * c)
        i += dt * (a + 2 * b + 2 * c + d) / 6
    return i


def probe(source):
    spec = specification(source)
    doc = generate_algorithm(spec, source)
    model = compile_model(spec, source)
    sequence = {"inputs": []}
    rows = []
    cases = []
    for rpm in range(-4000, 4001, 100):
        w = P * rpm * math.tau / 60
        i, u = 1 + 2j, 10 + 0j
        sequence["inputs"].append(sample(i, u, w, T))
        exact = step(model, i, u, w, T)
        half = step(model, i, u, w, T / 2)
        uh = u * cmath.exp(-1j * w * T / 2)
        composed = step(model, half, uh, w, T / 2)
        ref = native(i, u, w)
        printed_eq4 = printed_step(i, u, w, T)
        printed_composed = printed_step(printed_step(i, u, w, T / 2), uh, w, T / 2)
        a, b, c = coefficients(w, T, True)
        # Eq. 6 plus Eq. 7, evaluated at the same parameters in Delta and X.
        # Only exp(sigma*T) is truncated here. The two +F terms sum to -c.
        a1 = (1 - R / L * T) * cmath.exp(-1j * w * T)
        printed_eq67 = a1 * i + b * u - c
        row = [
            w, i.real, i.imag, u.real, u.imag, exact.real, exact.imag, ref.real, ref.imag,
            abs(exact - ref), abs(exact - composed), abs(printed_composed - printed_eq4),
            abs(2 * c), abs((a - a1) * i), abs(printed_eq4 - printed_eq67),
            abs(printed_eq4 - exact), printed_eq4.real, printed_eq4.imag,
            printed_eq67.real, printed_eq67.imag, abs(i) * math.sin(w * T),
        ]
        cases.append(dict(rpm=rpm, case_index=len(rows)))
        rows.append(row)
    columns = (
        "omega_rad_s initial_d_a initial_q_a hold_start_d_v hold_start_q_v corrected_d_a "
        "corrected_q_a native_d_a native_q_a native_error_a composition_error_a "
        "printed_composition_error_a printed_sign_error_a printed_taylor_error_a "
        "printed_regression_gap_a printed_input_error_a printed_eq4_d_a printed_eq4_q_a "
        "printed_eq67_d_a printed_eq67_q_a signed_gate_a"
    ).split()
    replay_columns, run_rows, receipt = run_generated(doc, source, sequence)
    # Compare the actual replay output to the physical witness (sorted output
    # names are guaranteed by the existing runner).
    d, q = [replay_columns.index("output." + n) for n in ("id_next", "iq_next")]
    replay_error = max(
        math.hypot(run[d] - row[5], run[q] - row[6])
        for run, row in zip(run_rows, rows, strict=True)
    )
    maxima = {
        name: max(abs(row[j]) for row in rows)
        for j, name in enumerate(columns)
        if name.endswith(("_error_a", "_gap_a")) or name == "signed_gate_a"
    }
    passed = (
        maxima["native_error_a"] < 1e-9 and maxima["composition_error_a"] < 1e-12
        and maxima["printed_composition_error_a"] > 1e-3 and maxima["printed_sign_error_a"] > 1
        and min(row[-1] for row in rows) < 0 and replay_error < 1e-12
    )
    evidence = dict(
        schema="oeal.he-zoh-component-candidate/2", doi=DOI,
        source_manifest=source, description=doc["description"], pipeline_receipt=receipt,
        binding_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        parameters=dict(R_ohm=R, L_H=L, psi_Wb=PSI, p=P, T_s=T),
        model_scope=DOMAIN, evidence_level="model_simulated",
        scientific_acceptance="not_evaluated", closed_loop_admission="blocked",
        blockers=[
            "Eq. 5 voltage integral vs Eq. 3 projection; Eq. 4 vs Eq. 6–7 EMF convention",
            "FFRLS and inverter dead-time not implemented",
            "no registered IR study or reviewed confirmation profile",
        ],
        status="component_checks_passed" if passed else "component_checks_failed",
        cases=cases, metrics=maxima | dict(replay_error_a=replay_error),
        trace=stream(
            columns, rows, "Each row is an independent reset case, NOT a continuous time trace. "
            "Initial state/voltage at t=0; outputs at T. Eq. 4 vs Eq. 6+7 total gap "
            "includes Taylor truncation; sign error isolates 2|F e|. Eq. 13 signed probe "
            "uses initial current norm and Ts=T, without applying any gate.",
        ),
    )
    return doc, sequence, evidence


def project(ledger, record):
    digest = record_ledger_object(ledger, record, verify_existing=True)
    desc = record["description"]
    units = (("R_ohm", "ohm"), ("L_H", "H"), ("psi_Wb", "Wb"), ("p", "1"), ("T_s", "s"))
    nodes = [
        _node("component", None, "Corrected He frozen SPMSM witness", DOI,
              "corrected scalar predictor; source discrepancies retained",
              [_param(k, record["parameters"][k], unit) for k, unit in units], []),
        *[
            _node(eq["name"], "component", eq["name"], eq["anchor"], eq["expr"], [], [])
            for eq in desc["equations"]
        ],
        _node("native", "component", "Native RK4", "oeal.models.pmsm.state_derivative",
              "prescribed speed", [], []),
        _node("negative", "component", "Printed alternatives", DOI,
              "Compare Eq. 4/5 and 6/7; signed Eq. 13 probe", [], []),
    ]
    traces = record["trace"]
    signals = []
    for col, unit in zip(traces["columns"], traces["units"], strict=True):
        owner = (
            "negative" if col.startswith(("printed", "signed")) else
            "native" if col.startswith("native") else "component"
        )
        epoch = "t=0" if col.startswith(("omega", "initial", "hold", "signed")) else "T"
        signals.append(_signal(col, owner, col, unit, epoch))
        next(n for n in nodes if n["id"] == owner)["signals"].append(col)
    return dict(
        ledger_object_sha256=digest, nodes=nodes, signals=signals,
        experiment=record["trace"], cases=record["cases"], metrics=record["metrics"],
        scientific_acceptance=record["scientific_acceptance"],
        closed_loop_admission=record["closed_loop_admission"],
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    ledger = args.output / "ledger"
    ledger.mkdir()
    source = ingest_source(SOURCE, citation=CITATION, source_kind="transcription")
    doc, sequence, record = probe(source)
    for name, data in (
        ("source", source), ("spec", doc["specification"]), ("generated", doc),
        ("sequence", sequence), ("evidence", record),
    ):
        _write_json(args.output / (name + ".json"), data)
    digest = record_ledger_object(ledger, record)
    _write_json(args.output / "view.json", project(ledger, record))
    print(digest, record["status"], record["metrics"])
    return int(record["status"] != "component_checks_passed")


if __name__ == "__main__":
    raise SystemExit(main())

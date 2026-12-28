"""Jiang Eq. (12) corrected frozen-frame inverse component, no admission."""

import argparse
import cmath
import hashlib
import math
from pathlib import Path

import numpy as np

from benchmarks.reproduce_hu_fscd import Case, advance_electrical
from oeal.agent_tools import record_ledger_object
from oeal.algorithm_model import compile_model
from oeal.models import MotorParameters
from oeal.paper_pipeline import _write_json, generate_algorithm, run_generated
from oeal.paper_source import ingest_source
from oeal.studies import stream

SOURCE = Path(__file__).resolve().parents[1] / "examples/paper/jiang_inverse_binding.md"
DOI = "10.3390/machines13110995"
R, LD, LQ, PSI, H, POLE = .54, .0058, .0069, .18, .0005, 22
MOTOR = MotorParameters(R, LD, LQ, PSI, POLE, .1)


def specification(source):
    txt = source["pages"][0]["text"]
    eqs = []
    for prefix, name, expr in (("d-axis inverse", "ud", "R*id+Ld*(td-id)/h+ed"),
                             ("q-axis corrected inverse", "uq", "R*iq+Lq*(tq-iq)/h+eq")):
        start = txt.index(prefix)
        end = txt.index("\n", start)
        eqs.append(dict(name=name, unit="V", expr=expr, anchor=dict(page=1, start=start, end=end,
            sha256=hashlib.sha256(txt[start:end].encode()).hexdigest())))
    return dict(schema="oeal.algorithm-spec/1", id="jiang-eq8-inverse-corrected",
        source_sha256=source["source_sha256"], period_s=H,
        assumptions=[
            "Corrected component; known synchronized current, fixed sample period and parameters",
                     "Frozen-frame Euler target and PM flux increment supplied by scoped host"],
        inputs=dict(id="A", iq="A", td="A", tq="A", ed="V", eq="V"),
        parameters={k: dict(unit=unit, value=v) for k, unit, v in
                    (("R", "V/A", R), ("Ld", "V*s/A", LD), ("Lq", "V*s/A", LQ), ("h", "s", H))},
        states={}, equations=eqs, outputs=dict(ud="ud", uq="uq"), updates={})


def forward(i, u, e):
    v = u - R * i - e
    return i + H * complex(v.real / LD, v.imag / LQ)


def probe(source):
    spec = specification(source)
    doc = generate_algorithm(spec, source)
    model = compile_model(spec, source)
    seq = {"inputs": []}
    rows = []
    for rpm in (0, 370, -370):
        omega = POLE * rpm * math.tau / 60
        turn = cmath.exp(1j * omega * H)
        e = PSI * (turn - 1) / H
        for i in (2j, 1 + 1j):
            ref = .1 + 2.2j
            target = ref * turn
            sample = dict(
                id=i.real, iq=i.imag, td=target.real, tq=target.imag, ed=e.real, eq=e.imag,
            )
            seq["inputs"].append(sample)
            out = model.step(sample, model.initial_state)["outputs"]
            u = complex(out["ud"], out["uq"])
            literal = u + 1j * R * (i.real - i.imag)
            corrected = forward(i, u, e) / turn
            printed = forward(i, literal, e) / turn
            # Native physically rotating IPMSM comparison; synthetic 400V bus
            # makes both commands feasible at these chosen cases, not a paper bus value.
            limit = 400 / math.sqrt(3)
            if max(abs(u), abs(literal)) >= limit:
                raise ValueError("infeasible synthetic comparison")
            case = Case(R, LD, omega / math.tau, H, 1, 0)
            physical = complex(*advance_electrical(
                case, MOTOR, np.array([i.real, i.imag]), 0, u.real, u.imag, 128,
            ))
            physical_printed = complex(*advance_electrical(
                case, MOTOR, np.array([i.real, i.imag]), 0, literal.real, literal.imag, 128,
            ))
            expected = 1j * H * R * (i.real - i.imag) / LQ / turn
            rows.append([
                omega, i.real, i.imag, target.real, target.imag, e.real, e.imag, u.real, u.imag,
                literal.real, literal.imag, corrected.real, corrected.imag,
                printed.real, printed.imag,
                abs(corrected - ref), abs(printed - ref), abs(printed - ref - expected),
                physical.real, physical.imag, abs(physical - ref), abs(physical_printed - ref),
                limit - max(abs(u), abs(literal))])
    cols, replay, receipt = run_generated(doc, source, seq)
    d, q = (cols.index("output." + v) for v in ("ud", "uq"))
    replay_error = max(
        abs(complex(rep[d], rep[q]) - complex(row[7], row[8]))
        for rep, row in zip(replay, rows, strict=True)
    )
    maxima = dict(corrected_euler_error_a=max(row[15] for row in rows),
           literal_euler_error_a=max(row[16] for row in rows),
           residual_formula_error_a=max(row[17] for row in rows),
           native_error_a=max(row[20] for row in rows),
           native_literal_error_a=max(row[21] for row in rows),
           min_voltage_margin_v=min(row[22] for row in rows), replay_error_v=replay_error)
    passed = (maxima["corrected_euler_error_a"] < 1e-12 and maxima["literal_euler_error_a"] > .07
            and maxima["residual_formula_error_a"] < 1e-12 and maxima["replay_error_v"] < 1e-12)
    evidence = dict(doi=DOI, status="corrected_component_passed" if passed else "failed",
        scientific_acceptance="not_evaluated", closed_loop_admission="blocked",
        source_manifest=source, description=doc["description"], pipeline_receipt=receipt,
        metrics=maxima, bus_v=400.,
        scope="Euler inverse only; native error is a mismatch witness, not full simulation "
              "reproduction; no CM selection, delay compensation or full closed loop.",
        trace=stream(
            ("omega_rad_s id_a iq_a target_d_a target_q_a emf_d_v emf_q_v corrected_d_v "
             "corrected_q_v printed_d_v printed_q_v euler_d_a euler_q_a literal_d_a literal_q_a "
             "corrected_euler_error_a literal_euler_error_a residual_formula_error_a native_d_a "
             "native_q_a native_error_a native_literal_error_a margin_v").split(),
            rows, "Each row independent reset case at k+1. Euler and native outputs evaluated at "
            "k+2 after frame change.",
        ))
    return doc, seq, evidence


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("output", type=Path)
    args = p.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    source = ingest_source(
        SOURCE, citation=DOI + " independent correction", source_kind="transcription",
    )
    doc, seq, r = probe(source)
    for name, data in (("source", source), ("spec", doc["specification"]), ("generated", doc),
                       ("sequence", seq), ("evidence", r)):
        _write_json(args.output / (name + ".json"), data)
    ledger = args.output / "ledger"
    ledger.mkdir()
    print(record_ledger_object(ledger, r), r["status"], r["metrics"])
    return int(r["status"] != "corrected_component_passed")

if __name__ == "__main__":
    raise SystemExit(main())

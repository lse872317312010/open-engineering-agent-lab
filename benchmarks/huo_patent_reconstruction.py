"""Bounded patent claim comparison on OEAL native fixed-speed electrical fixture."""

import argparse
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

SOURCE = Path(__file__).resolve().parents[1] / "examples/paper/huo_patent_reconstruction.md"
CITATION = "CN115395842B claims 3–6; related publication, not DOI reconstruction"
I_BASE_A, H, R, L = 1.0, 25e-6, .3, .0008
MOTOR = MotorParameters(R, L, L, .03, 7, .002)
CASE = Case(R, L, 0, H, 1, 0)


def normalized_tan(error_a):
    """Synthetic dimensionless normalization, bounded away from tan singularity."""
    e = error_a / I_BASE_A
    if not math.isfinite(e) or abs(e) >= math.pi / 2:
        raise ValueError("outside synthetic tangent domain")
    return math.tan(e)


def specification(source):
    text = source["pages"][0]["text"]
    equations = []
    for name, line, expr in (
        ("dn", "Common d-axis term", "id+x*td"),
        ("q_literal", "Claim 4, literal", "iq+y*td"),
        ("q_axis", "Claim 5, recursive", "iq+y*tq"),
    ):
        start = text.index(line)
        end = text.index("\n", start)
        equations.append(dict(
            name=name, unit="A", expr=expr,
            anchor=dict(page=1, start=start, end=end,
                        sha256=hashlib.sha256(text[start:end].encode()).hexdigest()),
        ))
    return dict(
        schema="oeal.algorithm-spec/1", id="huo-related-patent-claim-witness",
        source_sha256=source["source_sha256"], period_s=H,
        assumptions=["independent reset cases, not a physical timing sequence",
                     "td/tq are host computed with assumed 1 A normalization"],
        inputs={"id": "A", "iq": "A", "td": "1", "tq": "1", "x": "A", "y": "A"},
        parameters={}, states={}, equations=equations,
        outputs={e["name"]: e["name"] for e in equations}, updates={},
    )


def probe():
    source = ingest_source(SOURCE, citation=CITATION, source_kind="transcription")
    spec = specification(source)
    generated = generate_algorithm(spec, source)
    model = compile_model(spec, source)
    cases, sequence = [], {"inputs": []}
    # Six signed independent current errors, two gain and held-voltage combinations.
    for ed, eq in ((0., .4), (.4, 0.), (-.4, .2), (.2, -.4), (.4, .4), (0., 0.)):
        for x, y, ud, uq in ((.25, .25, .0, 3.2), (.5, .5, 3.2, -.0)):
            sample = dict(id=.1, iq=.2, td=normalized_tan(ed), tq=normalized_tan(eq), x=x, y=y)
            sequence["inputs"].append(sample)
            got = model.step(sample)["outputs"]
            independent = (sample["id"] + x * math.tan(ed),
                           sample["iq"] + y * math.tan(ed),
                           sample["iq"] + y * math.tan(eq))
            names = ("dn", "q_literal", "q_axis")
            if max(abs(got[k] - v) for k, v in zip(names, independent, strict=True)) > 1e-12:
                raise ValueError("claim arithmetic mismatch")
            start = np.array([sample["id"], sample["iq"]])
            mid = advance_electrical(CASE, MOTOR, start, 0., ud, uq, 32)
            a = math.exp(-R * H / L)
            exact = a * start + (1-a) * np.array([ud, uq]) / R
            if np.max(np.abs(mid-exact)) > 1e-10:
                raise ValueError("native locked shaft midpoint differs from analytic RL")
            literal = [got["dn"], got["q_literal"]]
            axis = [got["dn"], got["q_axis"]]
            cases.append(dict(
                error_d_a=ed, error_q_a=eq, sample=sample, held_voltage_v=[ud, uq],
                literal_prediction_a=literal, axis_prediction_a=axis,
                native_midpoint_a=mid.tolist(), independent_exact_a=exact.tolist(),
                q_branch_difference_a=abs(literal[1]-axis[1]),
                literal_midpoint_error_a=float(np.linalg.norm(mid-literal)),
                axis_midpoint_error_a=float(np.linalg.norm(mid-axis)),
            ))
    cols, rows, receipt = run_generated(generated, source, sequence)
    report = dict(
        schema="oeal.related-patent-witness/1", source=CITATION,
        original_paper="10.15938/j.emc.2024.09.014", paper_status="blocked_full_source",
        evidence_level="model_simulated", scientific_acceptance="not_evaluated",
        closed_loop_admission="blocked", source_manifest=source,
        generated_model=generated, sequence=sequence, execution_receipt=receipt,
        arithmetic_trace=dict(columns=cols, samples=rows), cases=cases,
        limitations=["synthetic Ibase and gains, no author tuning",
                     "isolated locked-shaft voltage hold, not a closed-loop timing design",
                     "no PWM implementation, no switching frequency or bandwidth conclusion"],
    )
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    output = parser.parse_args().output
    report = probe()
    output.mkdir(parents=True, exist_ok=False)
    ledger = output / "ledger"
    ledger.mkdir()
    digest = record_ledger_object(ledger, report)
    if record_ledger_object(ledger, report, verify_existing=True) != digest:
        raise ValueError("ledger verification failed")
    _write_json(output / "result.json", report | {"ledger_sha256": digest})
    print(digest, len(report["cases"]), max(c["q_branch_difference_a"] for c in report["cases"]))


if __name__ == "__main__":
    main()

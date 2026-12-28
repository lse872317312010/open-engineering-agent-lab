"""Huo article arithmetic and first-hit timing, no closed-loop admission."""

import argparse
import hashlib
import math
from pathlib import Path

from oeal.agent_tools import record_ledger_object
from oeal.algorithm_model import compile_model
from oeal.paper_pipeline import _write_json, generate_algorithm, run_generated
from oeal.paper_source import ingest_source, verify_source

SOURCE = Path(__file__).resolve().parents[1] / "examples/paper/huo_paper_binding.md"
PDF_SHA = "840e691c5528b51bad8f3c7c7fba9cc621bf63cf60fad1a6a0a417584c0234a9"
CITATION = "Huo et al. 2024, DOI:10.15938/j.emc.2024.09.014"
URL = "https://emc.hrbust.edu.cn/#/digest?ArticleID=6188"
# Extracted with pdftotext:25.03.0; visually cross-checked printed pp.165–166.
PDF_ANCHORS = {
    "eq7_d": (4, 1558, 1607, "3d14df801f276271e00cd05e5a7aa2eb7a9fa777b6a08e44db5d4fb6d516fd7c"),
    "eq7_q": (4, 1608, 1657, "a40cc37cb78712ccde86dda3b86e166adef654efe38de806c83ab81b98dfb8ba"),
    "eq8_d": (5, 7, 53, "608f4fbfd6deecf06d7d95a4eb75541ecd4c5186bed07c945ef8e6ee6d046135"),
    "eq8_q": (5, 54, 100, "5c86f3fdab55106f3b278e8eae7f12d6355300e53d3221dbb3f4e9ffe040d371"),
    "eq9_d": (5, 130, 160, "50e8e8a1c5c57a55bb06912c0acd733f41a1855a2da3bd88cc5b95ff71b0d117"),
    "eq9_q": (5, 167, 197, "16f3b78061c19a1aef952e95c80da45aaefc67a52158acada052c36f95b12b00"),
}


def digest(text):
    return hashlib.sha256(text.encode()).hexdigest()


def verify_pdf(path):
    """Optional local-file verification; raw PDF and extracted text are not emitted."""
    paper = ingest_source(path, citation=CITATION)
    verify_source(paper, path)
    if paper["source_sha256"] != PDF_SHA or len(paper["pages"]) != 8:
        raise ValueError("publisher PDF identity differs")
    if paper["extractor"] != "pdftotext:25.03.0":
        raise ValueError("reviewed offsets require pdftotext 25.03.0")
    for page, start, end, sha in PDF_ANCHORS.values():
        if digest(paper["pages"][page - 1]["text"][start:end]) != sha:
            raise ValueError("reviewed source anchor differs")
    return {"source_sha256": PDF_SHA, "extractor": paper["extractor"],
            "page_sha256": [pg["sha256"] for pg in paper["pages"]]}


def spec(source):
    text = source["pages"][0]["text"]
    # Tangent evaluated separately on explicitly dimensionless synthetic inputs.
    equations = []
    for name, marker, expr in (
        ("ed", "Page 166 Eq. (8): d error", "rd-id"),
        ("eq_literal", "Page 166 Eq. (8): printed q error", "rq-id"),
        ("eq_axis", "Hypothesis, not a published correction", "rq-iq"),
        ("id2", "Page 165 Eq. (7): reconstruct the d", "id+x*td"),
        ("iq2_literal", "Page 165 Eq. (7): reconstruct the q", "iq+y*tql"),
        ("iq2_axis", "Page 165 Eq. (7): reconstruct the q", "iq+y*tqa"),
    ):
        start = text.index(marker)
        end = text.index("\n", start)
        equations.append(dict(name=name, unit="A", expr=expr,
                              anchor=dict(page=1, start=start, end=end,
                                          sha256=digest(text[start:end]))))
    return dict(schema="oeal.algorithm-spec/1", id="huo-paper-equation-witness",
                source_sha256=source["source_sha256"], period_s=25e-6,
                assumptions=["synthetic independent examples, not a closed-loop timing trace",
                             "host tangent of current errors divided by assumed 1 A"],
                inputs={"id": "A", "iq": "A", "rd": "A", "rq": "A", "x": "A", "y": "A",
                        "td": "1", "tql": "1", "tqa": "1"},
                parameters={}, states={}, equations=equations, updates={},
                outputs={e["name"]: e["name"] for e in equations})


def normalized_tan(e):
    if not math.isfinite(e) or abs(e) >= math.pi / 2:
        raise ValueError("outside synthetic tangent domain")
    return math.tan(e)


def pwm_cycle(updates, *, half=50, first_hit=True):
    """Integer interior compare counts, update-before-compare, start low.

    Half-open period; peak belongs to down phase. These timer conventions are
    assumed. Strict equality is an event, not comparison of average voltages.
    """
    if type(half) is not int or half < 2 or 0 not in updates:
        raise ValueError("invalid carrier or missing initial compare")
    if any(type(u) is not int or type(c) is not int or not 0 <= u < 2*half
           or not 0 < c < half for u, c in updates.items()):
        raise ValueError("strict interior compare and valid update times required")
    on = False
    latched = [False, False]
    edges, hits = [], []
    compare = updates[0]
    for t in range(2 * half):
        compare = updates.get(t, compare)
        direction = int(t >= half)
        count = t if direction == 0 else 2 * half - t
        if first_hit:
            if count == compare and not latched[direction]:
                hits.append([t, direction])
                latched[direction] = True
                desired = direction == 0
            else:
                desired = on
        else:
            desired = count >= compare if direction == 0 else count > compare
        if desired != on:
            edges.append([t, int(desired)])
        on = desired
    return dict(edges=edges, hits=hits, final_state=int(on))


def probe(pdf=None):
    source = ingest_source(SOURCE, citation=CITATION, source_kind="transcription")
    specification = spec(source)
    generated = generate_algorithm(specification, source)
    model = compile_model(specification, source)
    evidence = []
    sequence = {"inputs": []}
    for id_, iq, rd, rq in ((0., .4, 0., .4), (.4, 0., .4, 0.),
                            (0., .4, 0., 0.), (.1, .2, .3, .4)):
        ed, eq_literal, eq_axis = rd-id_, rq-id_, rq-iq
        inputs = dict(id=id_, iq=iq, rd=rd, rq=rq, x=.25, y=.5, td=normalized_tan(ed),
                      tql=normalized_tan(eq_literal), tqa=normalized_tan(eq_axis))
        sequence["inputs"].append(inputs)
        got = model.step(inputs)["outputs"]
        expected = dict(ed=ed, eq_literal=eq_literal, eq_axis=eq_axis,
                        id2=id_+.25*math.tan(ed), iq2_literal=iq+.5*math.tan(eq_literal),
                        iq2_axis=iq+.5*math.tan(eq_axis))
        if any(abs(got[key]-value) > 1e-12 for key, value in expected.items()):
            raise ValueError("native replay differs from independent arithmetic")
        evidence.append(dict(inputs=inputs, outputs=got, reference=expected))
    gains = []
    for e, gain in ((.1, 2.), (1., 2.), (1., 1.), (1.5, .5), (2., 1.)):
        # The final case deliberately crosses the principal tangent domain:
        # a raw evaluation can point away from reference and is never admitted.
        delta = gain * math.tan(e)
        gains.append(dict(error=e, gain=gain, delta=delta, bound=2*abs(e),
                          satisfies_bound=abs(delta) <= 2*abs(e), toward_reference=e*delta >= 0))
    if [r["satisfies_bound"] for r in gains[:4]] != [False, False, True, False]:
        raise ValueError("gain counterexamples not reproduced")
    if gains[-1]["toward_reference"]:
        raise ValueError("outside-domain direction witness differs")
    schematic = {0: 15, 25: 32, 50: 27, 75: 10}
    ordinary = pwm_cycle(schematic, first_hit=False)
    limited = pwm_cycle(schematic)
    missed = pwm_cycle({0: 30, 20: 10})
    if len(ordinary["edges"]) != 6 or limited["edges"] != [[15, 1], [73, 0]]:
        raise ValueError("first-hit figure witness differs")
    if missed["hits"] != [[90, 1]] or missed["edges"]:
        raise ValueError("missing-up-hit counterexample differs")
    count = 0
    for a in range(1, 50):
        for b in range(1, 50):
            cycle = pwm_cycle({0: a, 50: b})
            if cycle["edges"] != [[a, 1], [100-b, 0]] or cycle["final_state"] != 0:
                raise ValueError("interior-extrema carrier differs")
            count += 1
    cols, rows, receipt = run_generated(generated, source, sequence)
    return dict(schema="oeal.huo-paper-witness/1", source_url=URL, source_pdf_sha256=PDF_SHA,
                source_status="full_source_obtained", source_verified_this_run=pdf is not None,
                pdf_verification=verify_pdf(pdf) if pdf is not None else None,
                source_anchors=PDF_ANCHORS, scientific_acceptance="not_evaluated",
                closed_loop_admission="blocked", evidence_level="model_simulated",
                source_manifest=source, generated_model=generated, sequence=sequence,
                execution_receipt=receipt, arithmetic_trace=dict(columns=cols, samples=rows),
                equation_cases=evidence, gain_cases=gains,
                pwm=dict(ordinary=ordinary, first_hit=limited, missed=missed,
                         extrema_carriers=count),
                limitations=["no author erratum; axis-restored is a hypothesis",
                             "no exact PI implementation or selected gains",
                             "no original motor R/L/flux; no bandwidth reproduction",
                             "no hardware; endpoint and ordering assumptions"])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--pdf", type=Path, help="local publisher PDF, not redistributed")
    args = parser.parse_args()
    report = probe(args.pdf)
    args.output.mkdir(parents=True, exist_ok=False)
    ledger = args.output / "ledger"
    ledger.mkdir()
    sha = record_ledger_object(ledger, report)
    if record_ledger_object(ledger, report, verify_existing=True) != sha:
        raise ValueError("ledger verification failed")
    _write_json(args.output / "result.json", report | {"ledger_sha256": sha})
    print(sha, len(report["equation_cases"]), report["pwm"]["extrema_carriers"])


if __name__ == "__main__":
    main()

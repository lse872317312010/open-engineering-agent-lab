"""File bindings for the three offline paper benchmarks. No registration or verifier hooks."""

import csv
import hashlib
import io
import platform
from pathlib import Path

import numpy as np

from oeal.agent_tools import record_ledger_object
from oeal.cli import main
from oeal.ir import document_hash
from oeal.model_view import _node, _param, _signal
from oeal.paper_pipeline import _write_json, run_generated
from oeal.paper_source import ingest_source, read_json, verify_source
from oeal.studies import stream

PAPER = Path(__file__).resolve().parents[1] / "examples/paper"


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def reviewed(paper, citation, expected):
    source = ingest_source(paper, citation=citation, source_kind="transcription")
    if source["source_sha256"] != expected:
        raise ValueError("transcription changed since review")
    return source


def equation(source, prefix, name, expr, unit):
    text = source["pages"][0]["text"]
    line = next(line for line in text.splitlines() if line.startswith(prefix))
    start = text.index(line)
    return dict(name=name, unit=unit, expr=expr, anchor=dict(
        page=1, start=start, end=start + len(line),
        sha256=hashlib.sha256(line.encode()).hexdigest(),
    ))


def replay(root, paper, source, spec, inputs):
    """Run the public CLI on the same samples, then bind raw CSV and receipt by replay."""
    root.mkdir(parents=True, exist_ok=False)
    _write_json(root / "spec.json", spec)
    _write_json(root / "sequence.json", {"inputs": inputs})
    manifest, generated = root / "source.json", root / "model.json"
    args = ["--source", str(manifest), "--paper", str(paper)]
    main(["paper-ingest", str(paper), "--source-kind", "transcription", "--citation",
          source["citation"], "--output", str(manifest)])
    main(["generate-algorithm", str(root / "spec.json"), *args, "--output", str(generated)])
    main(["run-algorithm", str(generated), *args, "--sequence", str(root / "sequence.json"),
          "--output", str(root / "run")])
    if (verify_source(read_json(manifest), paper) != source
            or read_json(generated)["specification"] != spec):
        raise ValueError("unexpected source or spec")
    columns, rows, receipt = run_generated(read_json(generated), source, {"inputs": inputs})
    expected = io.StringIO(newline="")
    csv.writer(expected).writerows([columns, *rows])
    trace = root / "run/trace.csv"
    receipt["trace_sha256"] = digest(trace)
    if (trace.read_bytes() != expected.getvalue().encode()
            or receipt != read_json(root / "run/receipt.json")):
        raise ValueError("replay or receipt mismatch")
    return receipt, columns, rows


def archive_stream(root, name, columns, rows, semantics):
    """Use studies' SI convention. Cases outside the registry stay outside its result schema."""
    data = stream(columns.split(), rows, semantics)
    if len(data["columns"]) != len(rows[0]) or not np.isfinite(data["samples"]).all():
        raise ValueError("invalid signal shape or nonfinite value")
    (root / "streams").mkdir(exist_ok=True)
    path = root / "streams" / f"{name}.csv"
    with path.open("x", newline="", encoding="utf-8") as f:
        csv.writer(f).writerows([data["columns"], *data["samples"]])
    return {k: v for k, v in data.items() if k != "samples"} | dict(
        csv=str(path.relative_to(root)), csv_sha256=digest(path), rows=len(rows),
        raw_sha256=document_hash(data),
    )


def publish(root, binding, doi, runs, streams, settings, blockers, checks):
    """Only project a verified, immutable evidence record. Signals point to the hashed CSVs."""
    ledger = root / "ledger"
    ledger.mkdir()
    models = {}
    nodes, signals = [], []
    for name, run in runs.items():
        model = read_json(root / name / "model.json")
        reference = root / name / "independent.csv"
        if reference.is_file():
            run["independent_sha256"] = digest(reference)
        if run["receipt"]["generated_model_sha256"] != document_hash(model):
            raise ValueError("unbound run")
        key = model["description"]["id"]
        if key in models:
            if models[key] != model["description"]:
                raise ValueError("ambiguous model id")
            continue
        models[key] = desc = model["description"]
        params = [_param(k, v["value"], v["unit"]) for k, v in desc["parameters"].items()]
        nodes.append(_node(key, None, key, desc["source_sha256"], desc["state_update"], params, []))
        nodes.extend(_node(key + "." + eq["name"], key, eq["name"], eq["anchor"],
                           eq["expr"], [], []) for eq in desc["equations"])
    for name, s in streams.items():
        if digest(root / s["csv"]) != s["csv_sha256"]:
            raise ValueError("signal CSV changed")
        owner = _node(name, None, name, s["csv"], s["sample_semantics"], [], [])
        nodes.append(owner)
        for col, unit in zip(s["columns"], s["units"], strict=True):
            key = name + "." + col
            owner["signals"].append(key)
            signal = _signal(key, name, col, unit, s["sample_semantics"])
            signals.append(signal | {"column": col, "run": name})
    record = dict(
        doi=doi, evidence_level="model_simulated", scientific_acceptance="not_evaluated",
        closed_loop_admission="blocked", full_paper_admission="blocked", blockers=blockers,
        status="component_checks_passed" if all(checks.values()) else "component_checks_failed",
        binding_sha256=digest(binding), replay_binding_sha256=digest(__file__),
        python=platform.python_version(), numpy=np.__version__, settings=settings, checks=checks,
        runs=runs, streams=streams, models=models,
    )
    sha = record_ledger_object(ledger, record)
    record_ledger_object(ledger, record, verify_existing=True)
    _write_json(root / "evidence.json", record | {"ledger_object_sha256": sha})
    _write_json(root / "view.json", dict(
        ledger_object_sha256=sha, nodes=nodes, signals=signals, settings=settings, models=models,
        experiment=dict(streams=streams, runs=runs, checks=checks, blockers=blockers,
                        scientific_acceptance="not_evaluated", closed_loop_admission="blocked"),
    ))
    print(sha, record["status"], checks)
    return int(not all(checks.values()))

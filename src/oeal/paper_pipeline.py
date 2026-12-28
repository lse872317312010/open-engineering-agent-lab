"""Local paper-to-model pipeline. Extraction/proposal and scientific acceptance stay separate."""

import csv
import hashlib
import json
import math
from pathlib import Path

from oeal.algorithm_model import compile_model
from oeal.ir import document_hash
from oeal.paper_source import read_json, verify_source

MAX_TICKS = 10_000


def _write_json(path: Path, document: dict) -> None:
    # Never replace a source, proposal or previous evidence.
    payload = json.dumps(document, ensure_ascii=False, indent=2, allow_nan=False) + "\n"
    with path.open("x", encoding="utf-8") as stream:
        stream.write(payload)


def write_manifest(path: Path, source: dict) -> None:
    """Persist the extracted local source, not an interpretation of its mathematics."""
    verify_source(source)
    path.parent.mkdir(parents=True, exist_ok=True)
    _write_json(path, source)


def generate_algorithm(spec: dict, source: dict) -> dict:
    """Compile the explicit source-bound equations into a deterministic execution artifact."""
    model = compile_model(spec, source)
    return {
        "schema": "oeal.generated-algorithm/1",
        "source_manifest_sha256": document_hash(source),
        "specification": spec,
        "description": model.description,
        "scientific_acceptance": "not_evaluated",
    }


def generate_file(spec_path: Path, manifest_path: Path, paper: Path, output: Path) -> Path:
    source = verify_source(read_json(manifest_path), paper)
    result = generate_algorithm(read_json(spec_path), source)
    output.parent.mkdir(parents=True, exist_ok=True)
    _write_json(output, result)
    return output


def run_generated(document: dict, source: dict, sequence: dict) -> tuple[list[str], list, dict]:
    """Revalidate the generated model and replay explicit input samples."""
    if not isinstance(document, dict) or "specification" not in document:
        raise ValueError("missing generated algorithm specification")
    spec = document["specification"]
    expected = generate_algorithm(spec, source)
    if document_hash(document) != document_hash(expected):
        raise ValueError("generated algorithm differs from source-bound compilation")
    if not isinstance(sequence, dict) or set(sequence) != {"inputs"}:
        raise ValueError("sequence requires only an inputs array")
    inputs = sequence["inputs"]
    if not isinstance(inputs, list) or not 1 <= len(inputs) <= MAX_TICKS:
        raise ValueError("invalid input sequence length")
    period = spec["period_s"]
    if not math.isfinite(period * len(inputs)):
        raise ValueError("input sequence time horizon overflows")
    model = compile_model(spec, source)
    state = model.initial_state
    groups = [
        ("input", sorted(spec["inputs"])),
        ("output", sorted(spec["outputs"])),
        ("state_before", sorted(spec["states"])),
        ("state_after", sorted(spec["states"])),
        ("equation", sorted(eq["name"] for eq in spec["equations"])),
    ]
    columns = ["tick", "time_s"] + [
        f"{prefix}.{name}" for prefix, names in groups for name in names
    ]
    rows = []
    for tick, sample in enumerate(inputs):
        result = model.step(sample, state)
        values = [sample, result["outputs"], state, result["state"], result["signals"]]
        row = [tick, tick * period]
        for (_, names), group in zip(groups, values, strict=True):
            row.extend(group[name] for name in names)
        rows.append(row)
        state = result["state"]
    return columns, rows, {
        "schema": "oeal.algorithm-run/1",
        "generated_model_sha256": document_hash(document),
        "source_manifest_sha256": document_hash(source),
        "input_sequence_sha256": document_hash(sequence),
        "ticks": len(rows),
        "period_s": period,
        "time_semantics": "one sampled controller execution per row; no physical plant or endpoint",
        "scientific_acceptance": "not_evaluated",
    }


def run_file(model_path: Path, manifest_path: Path, paper: Path, sequence_path: Path,
             output: Path) -> tuple[Path, Path]:
    source = verify_source(read_json(manifest_path), paper)
    document = read_json(model_path)
    sequence = read_json(sequence_path)
    columns, rows, receipt = run_generated(document, source, sequence)
    output.mkdir(parents=True, exist_ok=False)
    trace = output / "trace.csv"
    with trace.open("x", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(columns)
        writer.writerows(rows)
    receipt["trace_sha256"] = hashlib.sha256(trace.read_bytes()).hexdigest()
    receipt_path = output / "receipt.json"
    _write_json(receipt_path, receipt)
    return trace, receipt_path

"""Exact He publisher PDF + existing native acquisition + scoped FFRLS confirmation."""

import argparse
import csv
import hashlib
import math
import tempfile
from pathlib import Path

from benchmarks import he_ffrls as he
from oeal.agent_tools import record_ledger_object
from oeal.he_ffrls_confirmation import PDF, confirm
from oeal.ir import document_hash
from oeal.paper_pipeline import _write_json, generate_algorithm
from oeal.paper_source import read_json

PDF_BYTES = 3526564
NATIVE_INPUTS = "56d39a619fec8a4ff320fe7c2108c00f189f69907027a318f9c1643cae58b791"


def reviewed():
    source = he.source()
    document = generate_algorithm(he.specification(source), source)
    data, _, meta = he.acquire(500, False, periods=96, regulated=False)
    sequence = {
        "inputs": [
            he.as_sample(
                he.observations(pair, math.tau * 500 * he.P / 60, "independent", False, None)
            )
            for pair in data
        ]
    }
    if document_hash(sequence) != NATIVE_INPUTS:
        raise ValueError("reviewed native input sequence identity differs")
    return document, source, sequence, meta


def publish(source_pdf, output):
    pdf, out = Path(source_pdf).absolute(), Path(output).absolute()
    if pdf.resolve() != pdf or not pdf.is_file() or pdf.stat().st_size != PDF_BYTES:
        raise ValueError("exact unlinked He source required")
    raw = pdf.read_bytes()
    if not raw.startswith(b"%PDF-") or hashlib.sha256(raw).hexdigest() != PDF:
        raise ValueError("He source PDF bytes differ")
    if (
        out.exists()
        or out.is_symlink()
        or not out.parent.is_dir()
        or out.parent.resolve() != out.parent
    ):
        raise ValueError("fresh unlinked confirmation output required")
    document, source, sequence, meta = reviewed()
    report, witnesses, columns, rows = confirm(document, source, sequence)
    report.update(
        pdf_identity_checked_by_wrapper=True,
        publication_wrapper_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        native_acquisition_code_sha256=hashlib.sha256(Path(he.__file__).read_bytes()).hexdigest(),
        native_acquisition=dict(rpm=500, periods=96, method="independent regression", **meta),
        native_input_identity=NATIVE_INPUTS,
    )
    with tempfile.TemporaryDirectory(dir=out.parent) as tmp:
        stage = Path(tmp) / "confirmation"
        stage.mkdir()
        _write_json(stage / "model.json", document)
        report["model_file_sha256"] = hashlib.sha256(
            (stage / "model.json").read_bytes()
        ).hexdigest()
        for name, fields, records in (
            ("independent-cases", list(witnesses[0]), [list(w.values()) for w in witnesses]),
            ("trace", columns, rows),
        ):
            path = stage / (name + ".csv")
            with path.open("x", encoding="utf-8", newline="") as stream:
                writer = csv.writer(stream)
                writer.writerow(fields)
                writer.writerows(records)
            report[name + "_sha256"] = hashlib.sha256(path.read_bytes()).hexdigest()
        ledger = stage / "ledger"
        ledger.mkdir()
        digest = record_ledger_object(ledger, {"algorithm_confirmation": report})
        if (
            record_ledger_object(ledger, {"algorithm_confirmation": report}, verify_existing=True)
            != digest
        ):
            raise ValueError("He staged ledger differs")
        report["ledger_object_sha256"] = digest
        _write_json(stage / "confirmation.json", report)
        if read_json(stage / "confirmation.json") != report or out.exists() or out.is_symlink():
            raise ValueError("He staged confirmation differs or output no longer fresh")
        stage.rename(out)
    return out / "confirmation.json"


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-pdf", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        print(publish(args.source_pdf, args.output))
    except (ValueError, OSError, RuntimeError) as exc:
        parser.exit(1, f"{exc}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

"""Confirm one of four reviewed Zezula fault models; private fresh evidence."""

import argparse
import csv
import hashlib
import tempfile
from pathlib import Path

from benchmarks.frontier_zezula_fault import TEXT, compile_fault
from oeal.agent_tools import record_ledger_object
from oeal.ir import document_hash
from oeal.paper_pipeline import _write_json, generate_algorithm
from oeal.paper_source import read_json, verify_source
from oeal.zezula_confirmation import DOI, MODELS, PDF, SOURCE, confirm

PDF_BYTES = 17430431


def generated(rsc):
    if rsc not in MODELS:
        raise ValueError("unreviewed Rsc")
    d = compile_fault(rsc).description
    source = verify_source(
        dict(
            schema="oeal.paper-source/1",
            citation=DOI,
            source_kind="transcription",
            source_sha256=SOURCE,
            extractor="utf8",
            pages=[dict(page=1, text=TEXT, sha256=SOURCE)],
        )
    )
    spec = {
        k: d[k]
        for k in (
            "id",
            "source_sha256",
            "period_s",
            "assumptions",
            "inputs",
            "parameters",
            "states",
            "outputs",
            "updates",
        )
    }
    equations = {e["name"]: e for e in d["equations"]}
    spec.update(
        schema="oeal.algorithm-spec/1",
        equations=[
            {k: v for k, v in equations[n].items() if k != "dependencies"} for n in ("n", "d", "q")
        ],
    )
    document = generate_algorithm(spec, source)
    if document_hash(document["description"]) != MODELS[rsc]:
        raise ValueError("archived description identity differs")
    return document, source


def publish(rsc, source_pdf, output):
    pdf, out = Path(source_pdf).absolute(), Path(output).absolute()
    if pdf.resolve() != pdf or not pdf.is_file() or pdf.stat().st_size != PDF_BYTES:
        raise ValueError("exact unlinked author PDF required")
    raw = pdf.read_bytes()
    if not raw.startswith(b"%PDF-") or hashlib.sha256(raw).hexdigest() != PDF:
        raise ValueError("exact reviewed author PDF bytes differ")
    if (
        out.exists()
        or out.is_symlink()
        or out.parent.resolve() != out.parent
        or not out.parent.is_dir()
    ):
        raise ValueError("fresh unlinked output directory required")
    document, source = generated(rsc)
    report, witnesses, columns, rows = confirm(document, source)
    report["pdf_identity_checked_by_wrapper"] = True
    report["publication_wrapper_sha256"] = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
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
            raise ValueError("staged ledger verification failed")
        report["ledger_object_sha256"] = digest
        _write_json(stage / "confirmation.json", report)
        if read_json(stage / "confirmation.json") != report or out.exists() or out.is_symlink():
            raise ValueError("staged confirmation mismatch or output no longer fresh")
        stage.rename(out)
    return out / "confirmation.json"


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rsc", type=float, choices=tuple(MODELS), required=True)
    parser.add_argument("--source-pdf", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        print(publish(args.rsc, args.source_pdf, args.output))
    except (ValueError, OSError, RuntimeError) as exc:
        parser.exit(1, f"{exc}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

"""Publish Han linear discrete ESO exact source component confirmation."""

import argparse
import csv
import hashlib
import tempfile
from pathlib import Path

from oeal.agent_tools import record_ledger_object
from oeal.han_eso_confirmation import PDF, confirm
from oeal.paper_pipeline import _write_json, generate_algorithm
from oeal.paper_source import ingest_source, read_json

ROOT = Path(__file__).resolve().parents[1]
PDF_BYTES = 152358


def reviewed():
    notes = ROOT / "examples/paper"
    source = ingest_source(
        notes / "classic_han_eso.md",
        citation="Classic paper han_eso; derived transcription",
        source_kind="transcription",
    )
    document = generate_algorithm(read_json(notes / "classic_han_eso.json"), source)
    return document, source


def _sha(data):
    return hashlib.sha256(data).hexdigest()


def _file_bytes(path, size, digest):
    p = Path(path).absolute()
    if not p.is_file() or p.resolve() != p or p.stat().st_size != size:
        raise ValueError("exact unlinked Han source required")
    raw = p.read_bytes()
    if _sha(raw) != digest:
        raise ValueError("Han source bytes differ")
    return raw


def publish(source_pdf, output):
    if not _file_bytes(source_pdf, PDF_BYTES, PDF).startswith(b"%PDF-"):
        raise ValueError("Han source not PDF")
    out = Path(output).absolute()
    if (
        out.exists()
        or out.is_symlink()
        or not out.parent.is_dir()
        or out.parent.resolve() != out.parent
    ):
        raise ValueError("fresh unlinked confirmation output required")
    document, source = reviewed()
    report, witnesses, columns, rows = confirm(document, source)
    report.update(
        pdf_identity_checked_by_wrapper=True,
        publication_wrapper_sha256=_sha(Path(__file__).read_bytes()),
    )
    with tempfile.TemporaryDirectory(dir=out.parent) as tmp:
        stage = Path(tmp) / "confirmation"
        stage.mkdir()
        _write_json(stage / "model.json", document)
        report["model_file_sha256"] = _sha((stage / "model.json").read_bytes())
        for name, fields, records in (
            ("independent-cases", list(witnesses[0]), [list(v.values()) for v in witnesses]),
            ("trace", columns, rows),
        ):
            path = stage / (name + ".csv")
            with path.open("x", encoding="utf-8", newline="") as stream:
                writer = csv.writer(stream)
                writer.writerow(fields)
                writer.writerows(records)
            report[name + "_sha256"] = _sha(path.read_bytes())
        ledger = stage / "ledger"
        ledger.mkdir()
        digest = record_ledger_object(ledger, {"algorithm_confirmation": report})
        if (
            record_ledger_object(ledger, {"algorithm_confirmation": report}, verify_existing=True)
            != digest
        ):
            raise ValueError("Han staged ledger differs")
        report["ledger_object_sha256"] = digest
        _write_json(stage / "confirmation.json", report)
        if read_json(stage / "confirmation.json") != report or out.exists() or out.is_symlink():
            raise ValueError("Han staged output differs or destination no longer fresh")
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

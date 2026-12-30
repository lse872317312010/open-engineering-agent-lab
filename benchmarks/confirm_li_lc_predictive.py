"""Publish reviewed fixed LC confirmation using legacy EvidenceLib, not shared CLI."""

import argparse
import csv
import hashlib
import tempfile
from pathlib import Path

from benchmarks.li_lc_adrc import source as reviewed_transcription
from oeal.agent_tools import record_ledger_object
from oeal.ir import document_hash
from oeal.li_lc_confirmation import REVIEWED_PDF, SOURCE_MANIFEST, confirm
from oeal.paper_pipeline import _write_json
from oeal.paper_source import read_json

PDF_BYTES = 7597228
REVIEWED_MODEL = "5168cf60eced987bc9442b1a6cdc7b692d2de7b20447aabbdf62eea3a8328ea9"
REVIEWED_ARCHIVE_MODEL_FILE = "726d5bf3f2f14d59bc3570746915edf07cae507740547ac1b62908fba68f0218"


def _sha(raw):
    return hashlib.sha256(raw).hexdigest()


def _regular(path, limit):
    path = Path(path).absolute()
    if (
        path.resolve() != path
        or not path.is_file()
        or path.is_symlink()
        or not 0 < path.stat().st_size <= limit
    ):
        raise ValueError("exact unlinked local source/model file required")
    return path


def confirm_file(model: Path, source_pdf: Path, output: Path):
    """Exact PDF identity and fixed generated model, fresh local evidence only."""
    out = Path(output).absolute()
    if out.parent.resolve() != out.parent or not out.parent.is_dir() or out.is_symlink():
        raise ValueError("invalid or linked confirmation output location")
    if out.exists():
        raise FileExistsError("fresh confirmation output required")
    pdf = _regular(source_pdf, PDF_BYTES)
    raw = pdf.read_bytes()
    if len(raw) != PDF_BYTES or not raw.startswith(b"%PDF-") or _sha(raw) != REVIEWED_PDF:
        raise ValueError("reviewed LC source PDF bytes differ")
    model = _regular(model, 5_000_000)
    model_bytes = model.read_bytes()
    document = read_json(model)
    if model.read_bytes() != model_bytes or document_hash(document) != REVIEWED_MODEL:
        raise ValueError("reviewed LC generated model identity differs")
    source = reviewed_transcription()
    if document_hash(source) != SOURCE_MANIFEST:
        raise ValueError("reviewed LC source-manifest identity differs")
    report, witnesses, columns, rows = confirm(document, source)
    report.update(
        pdf_identity_checked_by_wrapper=True,
        pdf_identity_check_scope="exact reviewed publisher bytes; recurrence anchored in "
        "transcription",
        model_file_sha256=_sha(model_bytes),
        reviewed_archive_model_file_sha256=REVIEWED_ARCHIVE_MODEL_FILE,
        publication_wrapper_sha256=_sha(Path(__file__).read_bytes()),
    )
    # The existing EvidenceLib content-addressed object is the only durable
    # confirmation receipt. Stage both CSVs, the legacy ledger, and report
    # together before publishing an operator-local fresh directory.
    with tempfile.TemporaryDirectory(dir=out.parent) as tmp:
        stage = Path(tmp) / "confirmation"
        stage.mkdir()
        for name, fields, records in (
            ("independent-cases", list(witnesses[0]), [list(row.values()) for row in witnesses]),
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
            raise ValueError("LC staged confirmation ledger identity differs")
        report["ledger_object_sha256"] = digest
        _write_json(stage / "confirmation.json", report)
        if read_json(stage / "confirmation.json") != report:
            raise ValueError("LC staged confirmation report differs")
        if out.exists() or out.is_symlink():
            raise FileExistsError("confirmation output must remain fresh")
        stage.rename(out)
    return out / "confirmation.json"


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("model", type=Path)
    parser.add_argument("--source-pdf", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        result = confirm_file(args.model, args.source_pdf, args.output)
    except (ValueError, OSError, RuntimeError, ImportError) as exc:
        parser.exit(1, f"{exc}\n")
    print(f"scoped confirmation: {result}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

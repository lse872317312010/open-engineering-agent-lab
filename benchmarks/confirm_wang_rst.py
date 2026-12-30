"""Publish fixed nominal Wang RST source confirmation with existing native probe."""

import argparse
import csv
import hashlib
import tempfile
from pathlib import Path

from benchmarks import wang_rst_binding as w
from oeal.agent_tools import record_ledger_object
from oeal.ir import document_hash
from oeal.paper_pipeline import _write_json
from oeal.paper_source import read_json
from oeal.wang_rst_confirmation import PDF, confirm

PDF_BYTES = 1354191
NATIVE_INPUTS = "5477509adbce66842d40167530477c51cd9929f0e29e4a4f69a58caee557c808"


def reviewed():
    source = w.ingest_source(
        w.SOURCE,
        citation="Wang et al., DOI " + w.DOI + ", Eqs. 15–23; independent derivation",
        source_kind="transcription",
    )
    document, sequence, evidence = w.probe(source, 200, 2)
    if document_hash(sequence) != NATIVE_INPUTS or evidence["status"] != "bounded_fixture_passed":
        raise ValueError("reviewed Wang native probe differs")
    _, _, negative = w.probe(source, 200, 2, bus=48.0)
    if negative["status"] != "blocked_equilibrium_voltage" or negative["rows"] != 0:
        raise ValueError("Wang voltage headroom negative differs")
    return document, source, sequence, evidence["metrics"], negative


def publish(source_pdf, output):
    pdf, out = Path(source_pdf).absolute(), Path(output).absolute()
    if pdf.resolve() != pdf or not pdf.is_file() or pdf.stat().st_size != PDF_BYTES:
        raise ValueError("exact unlinked Wang source required")
    raw = pdf.read_bytes()
    if not raw.startswith(b"%PDF-") or hashlib.sha256(raw).hexdigest() != PDF:
        raise ValueError("Wang exact source PDF bytes differ")
    if (
        out.exists()
        or out.is_symlink()
        or not out.parent.is_dir()
        or out.parent.resolve() != out.parent
    ):
        raise ValueError("fresh unlinked confirmation output required")
    document, source, sequence, metrics, negative = reviewed()
    report, witnesses, columns, rows = confirm(document, source, sequence)
    report.update(
        pdf_identity_checked_by_wrapper=True,
        publication_wrapper_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        native_acquisition_code_sha256=hashlib.sha256(Path(w.__file__).read_bytes()).hexdigest(),
        native_acquisition=dict(bus_v=400.0, metrics=metrics),
        native_input_identity=NATIVE_INPUTS,
        low_bus_negative=negative,
    )
    with tempfile.TemporaryDirectory(dir=out.parent) as tmp:
        stage = Path(tmp) / "confirmation"
        stage.mkdir()
        _write_json(stage / "model.json", document)
        report["model_file_sha256"] = hashlib.sha256(
            (stage / "model.json").read_bytes()
        ).hexdigest()
        for name, fields, records in (
            ("independent-cases", list(witnesses[0]), [list(v.values()) for v in witnesses]),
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
            raise ValueError("Wang staged ledger identity differs")
        report["ledger_object_sha256"] = digest
        _write_json(stage / "confirmation.json", report)
        if read_json(stage / "confirmation.json") != report or out.exists() or out.is_symlink():
            raise ValueError("Wang staged confirmation or fresh destination differs")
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

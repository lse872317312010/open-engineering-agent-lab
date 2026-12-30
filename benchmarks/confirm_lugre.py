"""Publish fixed LuGre coherent held-feature confirmation and existing native clock checks."""

import argparse
import csv
import hashlib
import tempfile
from pathlib import Path

from benchmarks.classic_lugre_velocity import sampled_case
from benchmarks.classic_paper_components import lugre_features
from oeal.agent_tools import record_ledger_object
from oeal.lugre_confirmation import PDF, VELOCITIES, confirm
from oeal.paper_pipeline import _write_json, generate_algorithm
from oeal.paper_source import ingest_source, read_json

PDF_BYTES = 2783197
ROOT = Path(__file__).resolve().parents[1]


def reviewed():
    notes = ROOT / "examples/paper"
    source = ingest_source(
        notes / "classic_lugre.md",
        citation="Classic paper lugre; derived transcription",
        source_kind="transcription",
    )
    document = generate_algorithm(read_json(notes / "classic_lugre.json"), source)
    sequence = {"inputs": [lugre_features(v) for v in VELOCITIES * 12]}
    return document, source, sequence


def native_cases():
    fast, slow = (sampled_case(period) for period in (0.0001, 0.01))
    if (
        fast["terminated_scope_exceeded"]
        or slow["terminated_scope_exceeded"]
        or fast["native_steps"] != 30000
        or slow["native_steps"] != 30000
    ):
        raise ValueError("LuGre reviewed native cases differ")
    ratio = slow["tracking_rms_m_s"] / fast["tracking_rms_m_s"]
    if (
        ratio < 10
        or fast["compiled_force_max_n"] > 1e-10
        or slow["held_observer_state_max_m"] > 1e-12
    ):
        raise ValueError("LuGre sampled clock contrast differs")
    return dict(
        fast=fast,
        slow=slow,
        tracking_rms_ratio=ratio,
        scope=(
            "source Eq15-inspired observer; synthetic sampled clocks; "
            "native cases separate from recurrence sequence"
        ),
    )


def publish(source_pdf, output):
    pdf, out = Path(source_pdf).absolute(), Path(output).absolute()
    if pdf.resolve() != pdf or not pdf.is_file() or pdf.stat().st_size != PDF_BYTES:
        raise ValueError("exact unlinked LuGre source required")
    raw = pdf.read_bytes()
    if not raw.startswith(b"%PDF-") or hashlib.sha256(raw).hexdigest() != PDF:
        raise ValueError("LuGre source PDF identity differs")
    if (
        out.exists()
        or out.is_symlink()
        or not out.parent.is_dir()
        or out.parent.resolve() != out.parent
    ):
        raise ValueError("fresh unlinked confirmation output required")
    document, source, sequence = reviewed()
    report, witnesses, columns, rows = confirm(document, source, sequence)
    report.update(
        pdf_identity_checked_by_wrapper=True,
        publication_wrapper_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        feature_adapter_code_sha256=hashlib.sha256(
            (ROOT / "benchmarks/classic_paper_components.py").read_bytes()
        ).hexdigest(),
        native_observer_code_sha256=hashlib.sha256(
            (ROOT / "benchmarks/classic_lugre_velocity.py").read_bytes()
        ).hexdigest(),
        separate_native_clock_comparison=native_cases(),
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
            raise ValueError("LuGre staged ledger differs")
        report["ledger_object_sha256"] = digest
        _write_json(stage / "confirmation.json", report)
        if read_json(stage / "confirmation.json") != report or out.exists() or out.is_symlink():
            raise ValueError("LuGre staged output differs or destination no longer fresh")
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

"""Publish conditional Zwerger body-EKF confirmation, preserve listing and guard failures."""

import argparse
import csv
import hashlib
import tempfile
from pathlib import Path

from oeal.agent_tools import record_ledger_object
from oeal.ir import document_hash
from oeal.paper_pipeline import _write_json, generate_algorithm
from oeal.paper_source import read_json
from oeal.zwerger_confirmation import PDF, confirm

PDF_BYTES = 2136718
NATIVE_INPUTS = "3126c7564e1df650a979e140201b648e8eeecf4b92bf7911c8820c665aea3190"


def reviewed():
    try:
        from benchmarks import cd_zwerger as z
    except ImportError as exc:
        raise ValueError("native Zwerger acquisition requires SciPy") from exc

    source = z.reviewed(z.TEXT, f"Zwerger {z.DOI}, Eqs17–18,33–46,60–69, Listing 1", z.SHA)
    proposals, sequences, _, _, info = z.simulate(
        source, "body", family="full", ticks=200, speed=150.0, tuned=True, high=True
    )
    document = generate_algorithm(proposals[0], source)
    sequence = {"inputs": sequences[0]}
    if document_hash(sequence) != NATIVE_INPUTS or info["status"] != "complete":
        raise ValueError("Zwerger reviewed native input sequence differs")
    *_, negative = z.simulate(source, "body", family="full", ticks=200)
    if negative["status"] != "estimate_stop" or negative["steps"] != 18:
        raise ValueError("Zwerger reviewed untuned guard failure differs")
    return document, source, sequence, info, negative


def publish(source_pdf, output):
    pdf, out = Path(source_pdf).absolute(), Path(output).absolute()
    if pdf.resolve() != pdf or not pdf.is_file() or pdf.stat().st_size != PDF_BYTES:
        raise ValueError("exact unlinked Zwerger source required")
    raw = pdf.read_bytes()
    if not raw.startswith(b"%PDF-") or hashlib.sha256(raw).hexdigest() != PDF:
        raise ValueError("Zwerger source PDF bytes differ")
    if (
        out.exists()
        or out.is_symlink()
        or not out.parent.is_dir()
        or out.parent.resolve() != out.parent
    ):
        raise ValueError("fresh unlinked confirmation output required")
    document, source, sequence, info, negative = reviewed()
    report, witnesses, columns, rows = confirm(document, source, sequence)

    def summary(r):
        return {
            key: r[key]
            for key in (
                "mode",
                "curve_family",
                "high_torque",
                "speed_rad_s",
                "tuned",
                "lambda_per_s",
                "steps",
                "status",
                "last_L_h",
                "min_eigenvalue",
                "max_expm_a",
                "complex_step_J",
            )
        }

    report.update(
        pdf_identity_checked_by_wrapper=True,
        publication_wrapper_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        native_acquisition_code_sha256=hashlib.sha256(
            Path(__file__).with_name("cd_zwerger.py").read_bytes()
        ).hexdigest(),
        native_acquisition=summary(info),
        separate_untuned_guard_failure=summary(negative),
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
            raise ValueError("Zwerger staged ledger differs")
        report["ledger_object_sha256"] = digest
        _write_json(stage / "confirmation.json", report)
        if read_json(stage / "confirmation.json") != report or out.exists() or out.is_symlink():
            raise ValueError("Zwerger staged output differs or destination no longer fresh")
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

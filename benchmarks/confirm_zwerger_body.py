"""Publish conditional Zwerger body-EKF confirmation, preserve listing and guard failures."""

import argparse
import csv
import hashlib
import math
import tempfile
from pathlib import Path

from oeal.agent_tools import record_ledger_object
from oeal.ir import document_hash
from oeal.paper_pipeline import _write_json, generate_algorithm
from oeal.paper_source import ingest_source, read_json
from oeal.zwerger_confirmation import MANIFEST, MODEL, PDF, confirm

PDF_BYTES = 2136718
NATIVE_INPUTS = "3126c7564e1df650a979e140201b648e8eeecf4b92bf7911c8820c665aea3190"


ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "benchmarks/fixtures/zwerger_body_reviewed.json"
FIXTURE_SHA = "9e61863be67d77fb992f3eba885b0355e54566d01329ff154f078713c146ddc2"


def reviewed(fixture=FIXTURE):
    """Load the exact prior synthetic model/sample archive, not a fresh floating trajectory."""
    path = Path(fixture).absolute()
    if path.resolve() != path or not path.is_file():
        raise ValueError("exact unlinked Zwerger synthetic fixture required")
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != FIXTURE_SHA:
        raise ValueError("Zwerger synthetic fixture bytes differ")
    data = read_json(path)
    if path.read_bytes() != raw or data["schema"] != "oeal.zwerger-reviewed-synthetic/1":
        raise ValueError("Zwerger synthetic fixture differs")
    source = ingest_source(
        ROOT / "examples/paper/cd_zwerger.md",
        citation="Zwerger 10.1016/j.isatra.2024.12.037, Eqs17–18,33–46,60–69, Listing 1",
        source_kind="transcription",
    )
    document = generate_algorithm(data["specification"], source)
    sequence = data["sequence"]
    if (
        document_hash(document) != MODEL
        or document_hash(source) != MANIFEST
        or document_hash(sequence) != NATIVE_INPUTS
    ):
        raise ValueError("Zwerger exact reviewed model/input sequence differs")
    native_code = ROOT / "benchmarks/cd_zwerger.py"
    if (
        hashlib.sha256(native_code.read_bytes()).hexdigest()
        != data["native_acquisition_code_sha256"]
    ):
        raise ValueError("Zwerger archived acquisition code differs")
    info, negative = data["native_acquisition"], data["separate_untuned_guard_failure"]
    if (
        info["status"] != "complete"
        or info["steps"] != 200
        or (negative["status"] != "estimate_stop" or negative["steps"] != 18)
    ):
        raise ValueError("Zwerger archived native status differs")
    return document, source, sequence, info, negative


def verify_native_regression(document, source, sequence, info, negative):
    """Fresh behavior check with explicit numeric tolerances, never replace the archive."""
    try:
        from benchmarks import cd_zwerger as z
    except ImportError as exc:
        raise ValueError("native Zwerger acquisition requires SciPy") from exc
    if document_hash(document) != MODEL or document_hash(source) != MANIFEST:
        raise ValueError("wrong reviewed Zwerger native regression model")
    if document_hash(sequence) != NATIVE_INPUTS:
        raise ValueError("wrong exact reviewed Zwerger native regression input sequence")
    proposals, sequences, _, _, actual = z.simulate(
        source, "body", family="full", ticks=200, speed=150.0, tuned=True, high=True
    )
    # Raster-fit QR/SVD and floating trajectory differ slightly by BLAS/platform.
    # Only a/b/c can differ in the model; all other equation/state/clock metadata match.
    archived_spec = document["specification"]
    fresh_spec = proposals[0]
    for key in ("a", "b", "c"):
        a, b = archived_spec["parameters"][key], fresh_spec["parameters"][key]
        if a["unit"] != b["unit"] or not math.isclose(
            a["value"], b["value"], rel_tol=1e-9, abs_tol=1e-20
        ):
            raise ValueError("Zwerger fresh fit coefficient differs")
    normalized = fresh_spec | {
        "parameters": fresh_spec["parameters"]
        | {key: archived_spec["parameters"][key] for key in ("a", "b", "c")}
    }
    if normalized != archived_spec or len(sequences[0]) != len(sequence["inputs"]):
        raise ValueError("Zwerger fresh model or sample count differs")
    max_delta = 0.0
    for fresh, old in zip(sequences[0], sequence["inputs"], strict=True):
        if fresh.keys() != old.keys():
            raise ValueError("Zwerger fresh sample ports differ")
        for key in old:
            if not math.isfinite(fresh[key]):
                raise ValueError("Zwerger nonfinite fresh sample")
            max_delta = max(max_delta, abs(fresh[key] - old[key]))
    if max_delta > 2e-7:
        raise ValueError("Zwerger fresh trajectory exceeds reviewed tolerance")
    *_, failed = z.simulate(source, "body", family="full", ticks=200)
    for present, recorded in ((actual, info), (failed, negative)):
        if any(
            present[key] != recorded[key]
            for key in (
                "mode",
                "curve_family",
                "high_torque",
                "speed_rad_s",
                "tuned",
                "lambda_per_s",
                "status",
                "steps",
            )
        ):
            raise ValueError("Zwerger fresh behavioral scope differs")
        if (
            not all(
                math.isclose(a, b, rel_tol=1e-7, abs_tol=1e-10)
                for a, b in zip(present["last_L_h"], recorded["last_L_h"], strict=True)
            )
            or not 0 < present["min_eigenvalue"] < math.inf
            or not 0 <= present["max_expm_a"] < 1e-6
            or not 0 <= present["complex_step_J"] < 1e-6
        ):
            raise ValueError("Zwerger fresh native independent check differs")
    # Return the actual maximum for diagnostics; do not change the reviewed receipt identity
    # with platform-dependent floating values.
    return max_delta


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
    verify_native_regression(document, source, sequence, info, negative)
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
        reviewed_synthetic_fixture_sha256=FIXTURE_SHA,
        native_acquisition_scope="archived reviewed synthetic model and samples",
        fresh_native_behavioral_revalidation=True,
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

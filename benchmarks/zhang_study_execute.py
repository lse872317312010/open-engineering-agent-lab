"""Run one protected Zhang generated/native case and verify its actual new artifacts."""

import argparse
import csv
import io
import json
import tempfile
from dataclasses import asdict
from pathlib import Path

from benchmarks import frontier_zhang_flywheel as z
from benchmarks import zhang_study_replay as replay
from oeal import scheduled_current
from oeal.ir import document_hash
from tools.workbench.paper_zhang_evidence import COLS

BENCHMARK_SHA = "c8e43ecc89c8c854e68709fa911977aa676bf642bef3913dea0b602701da8096"
ARTIFACTS = ("generated.json", "trace.csv", "result.json", "receipt.json")


def _bound_code(module, path):
    expected = z.ROOT / path
    if Path(module.__file__).resolve() != expected or expected.is_symlink():
        raise ValueError("executed module path differs from reviewed local implementation")
    return z.sha(expected.read_bytes())


def _source_bundle(root):
    """Require canonical authorized local paths and the actual exact source bundle."""
    if root.resolve() != root or not root.is_dir():
        raise ValueError("invalid or linked exact source bundle root")
    pins = {}
    for module, pin in z.NATIVE:
        name = "src/" + module.__name__.replace(".", "/") + ".py"
        actual = _bound_code(module, name)
        if actual != pin:
            raise ValueError("native implementation hash mismatch")
        pins[name] = pin
    code = {
        "benchmarks/frontier_zhang_flywheel.py": _bound_code(
            z, "benchmarks/frontier_zhang_flywheel.py"
        ),
        "benchmarks/zhang_study_replay.py": _bound_code(replay, "benchmarks/zhang_study_replay.py"),
        "src/oeal/scheduled_current.py": _bound_code(
            scheduled_current, "src/oeal/scheduled_current.py"
        ),
    }
    if code["benchmarks/frontier_zhang_flywheel.py"] != BENCHMARK_SHA:
        raise ValueError("reviewed original benchmark hash mismatch")
    source, intake = z.load_source(root)
    # Pin exact original selected figure bytes, but do not claim a new image
    # envelope comparison or require Pillow for this current-only execution.
    figures = {}
    for number, (pin, *_) in z.FIGURES.items():
        name = f"fig{number:03}.jpg"
        z.pinned(root / name, pin)
        figures[name] = pin
    return source, intake, figures, pins, code


def render(source_root, case):
    """Execute the existing native generated controller once for one fixed case."""
    if case not in replay.REGISTRY:
        raise ValueError("unregistered execution case")
    protocol = replay.REGISTRY[case]
    source, intake, figures, pins, code = _source_bundle(Path(source_root).absolute())
    model, summary, rows = z.run_case(source, protocol.rpm, protocol.gain, 1.0, protocol.mode)
    if summary["case"] != case or summary["ticks"] != protocol.intervals:
        raise ValueError("native execution case or clock differs")
    stream = io.StringIO(newline="")
    writer = csv.writer(stream, lineterminator="\n")
    writer.writerow(COLS)
    writer.writerows(rows)
    trace = stream.getvalue().encode()
    # Verify the exact serialized records, including independent endpoint,
    # controller recurrence, voltage association, clock and scheduled metrics.
    reader = csv.DictReader(io.StringIO(trace.decode(), newline=""), strict=True)
    result = replay.evaluate_case(case, list(reader))
    if (
        summary["clip_count"] != result["issued_clip_count"]
        or result["current_samples"] != protocol.intervals + 1
        or result["reference_samples"] != protocol.intervals
        or result["independent_closed_replay_max_error_A"] > 2e-6
    ):
        raise ValueError("native execution independent evidence mismatch")
    if case == "12000-500-1.0-oracle":
        if summary["clip_count"] or summary["nominal_eq25_diff_a"] > 2e-7:
            raise ValueError("nominal scoped recurrence mismatch")
    elif case == "12000-1000-1.0-oracle":
        if summary["clip_count"] <= 0 or summary["nominal_eq25_diff_a"] <= 0.1:
            raise ValueError("high gain negative not retained")
    elif result["source_delay_compatible"] or summary["nominal_eq25_diff_a"] <= 0.1:
        raise ValueError("incorrect delay negative not retained")

    protected = dict(
        profile=replay.PROFILE,
        case=case,
        protocol=asdict(protocol),
        source_doi=z.DOI,
        source_pdf_sha256=z.PDF_SHA,
        source_transcription_sha256=z.TRANS_SHA,
        source_figures_sha256=figures,
        implementation_sha256=code,
        native_dependency_sha256=pins,
    )
    generated = z.jbytes(model)
    report = dict(
        schema="oeal.zhang.scheduled-execution/1",
        protected_model=protected,
        protected_model_sha256=document_hash(protected),
        generated_model_sha256=z.sha(generated),
        trace_sha256=z.sha(trace),
        source_ingest_strict_status=intake,
        executed_native_intervals=len(rows),
        native_source_summary=summary,
        independent_scheduled_replay=result,
        evidence_scope="new conditional fixed-speed source-clock native execution",
        source_figure_new_comparison=False,
        author_eso_verified=False,
        physical_duty_recorded=False,
        full_mechanical_state_recorded=False,
        b1_acceptance="not_evaluated",
        original_author_experiment_reproduced=False,
        scientific_acceptance=False,
        hardware_acceptance=False,
    )
    files = {
        "generated.json": generated,
        "trace.csv": trace,
        "result.json": z.jbytes(report),
    }
    files["receipt.json"] = z.jbytes(
        dict(
            schema="oeal.zhang.scheduled-execution-receipt/1",
            protected_model_sha256=report["protected_model_sha256"],
            executor_sha256=_bound_code_self(),
            artifacts={
                name: dict(sha256=z.sha(raw), bytes=len(raw)) for name, raw in files.items()
            },
        )
    )
    return files


def _bound_code_self():
    path = z.ROOT / "benchmarks/zhang_study_execute.py"
    if Path(__file__).resolve() != path or path.is_symlink():
        raise ValueError("execution adapter path mismatch")
    return z.sha(path.read_bytes())


def execute(source_root, output, case, *, verify_only=False, expected_receipt_sha256=None):
    """Fresh atomic local output, or byte-identical independently re-executed verification."""
    if case not in replay.REGISTRY:
        raise ValueError("unregistered execution case")
    output = Path(output).absolute()
    if (
        output.parent.resolve() != output.parent
        or not output.parent.is_dir()
        or output.is_symlink()
    ):
        raise ValueError("linked or invalid output location")
    if verify_only:
        if output.resolve() != output or not output.is_dir():
            raise ValueError("verification output must be existing unlinked directory")
        if {x.name for x in output.iterdir()} != set(ARTIFACTS):
            raise ValueError("execution receipt inventory differs")
        for name in ARTIFACTS:
            path = output / name
            if path.is_symlink() or not path.is_file():
                raise ValueError("linked or missing execution artifact")
        if (
            not isinstance(expected_receipt_sha256, str)
            or len(expected_receipt_sha256) != 64
            or z.sha((output / "receipt.json").read_bytes()) != expected_receipt_sha256
        ):
            raise ValueError("previously trusted execution receipt SHA-256 required")
    elif output.exists() or expected_receipt_sha256 is not None:
        raise ValueError("new execution requires fresh output and no expected receipt")
    files = render(source_root, case)
    receipt_sha = z.sha(files["receipt.json"])
    if verify_only:
        if receipt_sha != expected_receipt_sha256:
            raise ValueError("new execution receipt differs from protected receipt")
        for name, raw in files.items():
            path = output / name
            if path.is_symlink() or not path.is_file() or path.read_bytes() != raw:
                raise ValueError("new execution differs from recorded artifact: " + name)
        if {x.name for x in output.iterdir()} != set(ARTIFACTS):
            raise ValueError("execution receipt inventory changed")
    else:
        with tempfile.TemporaryDirectory(dir=output.parent) as tmp:
            stage = Path(tmp) / "result"
            stage.mkdir()
            for name, raw in files.items():
                path = stage / name
                path.write_bytes(raw)
                if path.read_bytes() != raw:
                    raise ValueError("staged execution artifact differs")
            if output.exists() or output.is_symlink():
                raise ValueError("execution output must remain fresh")
            stage.rename(output)
    return dict(
        case=case,
        receipt_sha256=receipt_sha,
        new_native_intervals=json.loads(files["result.json"])["executed_native_intervals"],
        verified_by_new_execution=bool(verify_only),
        b1_acceptance="not_evaluated",
    )


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-root", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--case", choices=replay.REGISTRY, required=True)
    parser.add_argument("--verify-only", action="store_true")
    parser.add_argument("--expected-receipt-sha256")
    a = parser.parse_args(argv)
    try:
        receipt = execute(
            a.source_root,
            a.out,
            a.case,
            verify_only=a.verify_only,
            expected_receipt_sha256=a.expected_receipt_sha256,
        )
    except (ValueError, OSError, RuntimeError, ImportError) as exc:
        parser.exit(1, f"{exc}\n")
    print(json.dumps(receipt, sort_keys=True, allow_nan=False))


if __name__ == "__main__":
    main()

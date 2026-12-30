"""Checkout-local explicit reviewed-paper executor; no catalog command runner or new solver."""

import argparse
import contextlib
import hashlib
import json
import os
import re
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path

from benchmarks import paper_study_hinkkanen as h
from benchmarks import zhang_study_execute as z
from benchmarks import zhang_study_replay as zr
from oeal.ir import document_hash

LC_DOI = "10.3390/en18112894"
LC_STUDY = "li_lc_native_v1"
LC_CASE = "all-reviewed-29"
LC_ENTRY_SHA = "72c536b3114d9fdcf756dee7049d440d8345cc178f63a4c8e2a803741d578f85"
Z_DOI = "10.3390/en13061458"
SHA = re.compile(r"[0-9a-f]{64}\Z")


@dataclass(frozen=True)
class Request:
    doi: str
    study_id: str
    case_id: str


@dataclass(frozen=True)
class DigestRef:
    identity_kind: str
    sha256: str


def _identity(request):
    if type(request) is not Request or any(
        type(value) is not str for value in (request.doi, request.study_id, request.case_id)
    ):
        raise ValueError("typed reviewed study request required")
    if request.doi == Z_DOI and request.study_id == zr.PROFILE and request.case_id in zr.REGISTRY:
        return "receipt_file_sha256"
    if request == Request(LC_DOI, LC_STUDY, LC_CASE):
        return "ledger_object_sha256"
    if request.doi == h.DOI and request.study_id == h.STUDY and request.case_id in h.CASES:
        return "ledger_object_sha256"
    raise ValueError("unregistered DOI/study/case; no execution admission")


def _output_location(path, verifying):
    out = Path(path).absolute()
    if out.parent.resolve() != out.parent or not out.parent.is_dir() or out.is_symlink():
        raise ValueError("invalid or linked output location")
    if verifying:
        if not out.is_dir() or out.resolve() != out:
            raise ValueError("verified output directory required")
    elif out.exists():
        raise ValueError("fresh output required")
    return out


def _tree(root, expected, *, label="LC"):
    """Bounded exact nested artifact inventory, hashes and size. Reject aliases."""
    if root.resolve() != root or not root.is_dir():
        raise ValueError(f"linked or invalid {label} output tree")
    seen = {}
    dirs = set()
    expected_dirs = {str(p) for n in expected for p in Path(n).parents if str(p) != "."}
    for current, children, files in os.walk(root, followlinks=False):
        p = Path(current)
        for name in children:
            child = p / name
            rel = str(child.relative_to(root))
            if child.is_symlink() or rel not in expected_dirs:
                raise ValueError(f"unexpected or linked {label} directory")
            dirs.add(rel)
        for name in files:
            child = p / name
            rel = str(child.relative_to(root))
            if child.is_symlink() or not child.is_file() or rel not in expected:
                raise ValueError(f"unexpected or linked {label} artifact")
            if child.stat().st_size > 5_000_000:
                raise ValueError(f"{label} artifact exceeds reviewed bound")
            raw = child.read_bytes()
            if len(raw) > 5_000_000:
                raise ValueError(f"{label} artifact exceeds reviewed bound")
            seen[rel] = dict(sha256=hashlib.sha256(raw).hexdigest(), bytes=len(raw))
    if set(seen) != expected or dirs != expected_dirs:
        raise ValueError(f"{label} artifact inventory incomplete")
    return seen


def _expected_lc(cases, digest):
    members = (
        "independent.csv",
        "model.json",
        "run/receipt.json",
        "run/trace.csv",
        "sequence.json",
        "source.json",
        "spec.json",
    )
    expected = {f"{case}/{name}" for case in (*cases, "ports") for name in members}
    expected |= {f"streams/{case}.csv" for case in cases}
    expected |= {"evidence.json", "view.json", f"ledger/{digest}.json"}
    return expected


def _check_lc_code(lc):
    from benchmarks import li_lc_adrc, paper_replay_evidence
    from oeal import (
        algorithm_model,
        current_control,
        multiphysics,
        paper_pipeline,
        paper_source,
        studies,
        transforms,
    )
    from oeal.models import lc_spmsm, pmsm

    pins = (
        (lc, "benchmarks/li_lc_native.py", LC_ENTRY_SHA),
        (
            li_lc_adrc,
            "benchmarks/li_lc_adrc.py",
            "adfbcf6d2876b73ced09e10183c039882b09f5edaf39c48b06749e14c85a6571",
        ),
        (
            paper_replay_evidence,
            "benchmarks/paper_replay_evidence.py",
            "4185df947322847f3b66cce6e120e3b69497a1ad3e0cf298a1effb95f783cfd3",
        ),
        (
            lc_spmsm,
            "src/oeal/models/lc_spmsm.py",
            "1cd6228476999a1491a4f178f97d7f54bce38fdcc47a5193a69175d5d2a37aeb",
        ),
        (
            algorithm_model,
            "src/oeal/algorithm_model.py",
            "4b626f9d96cc4f3763f6da2e11defc82e1c9fd8143d8a8885c1410b8c85d5984",
        ),
        (
            current_control,
            "src/oeal/current_control.py",
            "a8c89170cd9243892352890c0420cf34aaf6b621a5280b63f0079293ccbc9ff2",
        ),
        (
            multiphysics,
            "src/oeal/multiphysics.py",
            "093bd7a0374a262343661903f5908a4833d64a8906ba0d7c24ae35df684cbcae",
        ),
        (
            paper_pipeline,
            "src/oeal/paper_pipeline.py",
            "4e517c93a3de18e58a0d8cc53195eaa4ccc6805dbb43c35316697e168a0bb40f",
        ),
        (
            paper_source,
            "src/oeal/paper_source.py",
            "811d0f1593726687daa9f559574795ba95f64f44ab8a6fd6c6318df3b4c4b078",
        ),
        (
            studies,
            "src/oeal/studies.py",
            "c0c80073b5129969ac97cd3183b1d0db48ccac006130e5cc3c24a4951c194414",
        ),
        (
            transforms,
            "src/oeal/transforms.py",
            "2200ae16d249f61928be4ab471d24d10a01e60d900bc72f2744061f5164e47b0",
        ),
        (
            pmsm,
            "src/oeal/models/pmsm.py",
            "494ca5dd0bfeb062340ed3f2d67f814ad6afdd3f65e3fa44fcf35eb05e0e404f",
        ),
    )
    root = Path(__file__).resolve().parents[1]
    for module, relative, expected in pins:
        path = root / relative
        if (
            path.is_symlink()
            or Path(module.__file__).resolve() != path
            or hashlib.sha256(path.read_bytes()).hexdigest() != expected
        ):
            raise ValueError("reviewed LC implementation identity differs")
    # Existing source reader verifies the exact bundled transcription.
    li_lc_adrc.source()
    return {relative: expected for _, relative, expected in pins}


def _lc_evidence(root, expected_sha=None):
    from benchmarks import li_lc_adrc as source
    from benchmarks import li_lc_native as lc
    from tools.workbench.paper_lc_evidence import load_lc_projection

    path = root / "evidence.json"
    if path.is_symlink() or not path.is_file() or path.stat().st_size > 5_000_000:
        raise ValueError("invalid LC evidence object")
    report = json.loads(path.read_bytes())
    sha = report.get("ledger_object_sha256")
    if (
        not isinstance(sha, str)
        or not SHA.fullmatch(sha)
        or (expected_sha is not None and sha != expected_sha)
    ):
        raise ValueError("protected LC ledger identity differs")
    cases = tuple(lc.cases())
    if len(cases) != 29 or set(report["runs"]) != set(cases) | {"ports"}:
        raise ValueError("reviewed LC case inventory differs")
    tree = _tree(root, _expected_lc(cases, sha))
    # Reuse actual local model/receipt/stream/ledger validator for EVERY case,
    # not just a passing selected one. Exact rerun comparison covers port probes too.
    row = dict(
        doi=LC_DOI,
        input_policy="bundled",
        entrypoint=dict(path="benchmarks/li_lc_native.py", sha256=LC_ENTRY_SHA),
    )
    verified = [load_lc_projection(root, sha, case, row) for case in cases]
    status = report["status"]
    checks = report["checks"]
    if (
        type(checks) is not dict
        or not checks
        or any(type(v) is not bool for v in checks.values())
        or status
        != ("component_checks_passed" if all(checks.values()) else "component_checks_failed")
    ):
        raise ValueError("LC component check status differs")
    return dict(
        receipt=dict(
            identity_kind="ledger_object_sha256", sha256=sha, relative_name=f"ledger/{sha}.json"
        ),
        artifact_inventory_sha256=document_hash(tree),
        artifact_count=len(tree),
        source_kind="reviewed_bundled_transcription_not_original_pdf",
        source_sha256=source.SHA,
        source_pdf_sha256=None,
        execution_scope="generated_controller_native_fixed_speed_lc_plant",
        status=status,
        actual_case_count=len(verified),
        native_interval_count=sum(v["count"] for v in verified),
        source_clock_period_s=lc.T,
        cases=[
            dict(
                case=v["case"],
                status=v["status"],
                intervals=v["count"],
                period_s=v["period"],
                sample_semantics=v["semantics"],
                generated_model_sha256=v["model_sha"],
                controller_trace_sha256=v["controller_trace_sha"],
                native_stream_sha256=v["native_stream_sha"],
            )
            for v in verified
        ],
        model_view_sha256=tree["view.json"]["sha256"],
        component_checks=checks,
        closed_loop_admission=report["closed_loop_admission"],
    ), tree


def _run_lc(out, expected):
    import numpy as np

    from benchmarks import li_lc_native as lc

    try:
        import scipy
    except ImportError as exc:
        raise ValueError("LC requires SciPy; no fallback native plant") from exc

    # This explicit adapter is the only LC execution path. SciPy is a genuine
    # dependency; do not fall back to another plant or approximate integrator.
    pins = _check_lc_code(lc)
    if expected is not None:
        old, old_tree = _lc_evidence(out, expected.sha256)
    else:
        old, old_tree = None, None
    with tempfile.TemporaryDirectory(dir=out.parent) as tmp:
        stage = Path(tmp) / "result"
        with contextlib.redirect_stdout(sys.stderr):
            status = lc.run(stage)
        fresh, fresh_tree = _lc_evidence(stage, expected.sha256 if expected else None)
        if status != int(fresh["status"] != "component_checks_passed"):
            raise ValueError("LC execution return status differs from preserved evidence")
        if expected:
            if fresh != old or fresh_tree != old_tree:
                raise ValueError("LC fresh execution differs from recorded artifacts")
            # Re-read old inventory after native execution to reject a concurrent
            # change. This is a local trust model, not adversarial filesystem attestation.
            reread, reread_tree = _lc_evidence(out, expected.sha256)
            if reread != old or reread_tree != old_tree:
                raise ValueError("LC evidence changed during verification")
        else:
            if out.exists() or out.is_symlink():
                raise ValueError("fresh LC output must remain unused")
            stage.rename(out)
    return fresh | {
        "reviewed_implementation_sha256": pins,
        "execution_environment": {
            "python": sys.version.split()[0],
            "numpy": np.__version__,
            "scipy": scipy.__version__,
        },
    }


def execute(request, *, source_root=None, output, verify_receipt=None):
    """One typed protected request, explicit source-specific native execution.

    No arbitrary argv, plugin import, callbacks, downloads or generic study admission.
    """
    kind = _identity(request)
    if verify_receipt is not None and (
        type(verify_receipt) is not DigestRef
        or verify_receipt.identity_kind != kind
        or not isinstance(verify_receipt.sha256, str)
        or not SHA.fullmatch(verify_receipt.sha256)
    ):
        raise ValueError("typed receipt identity differs from reviewed study")
    if request.doi == LC_DOI and source_root is not None:
        raise ValueError("LC only admits its reviewed bundled transcription")
    if request.doi == h.DOI and source_root is not None:
        raise ValueError("Hinkkanen only admits its reviewed bundled transcription")
    if request.doi == Z_DOI and source_root is None:
        raise ValueError("Zhang exact authorized local source bundle required")
    out = _output_location(output, verify_receipt is not None)
    if request.doi == LC_DOI:
        result = _run_lc(out, verify_receipt)
    elif request.doi == h.DOI:
        result = h.execute(
            request.case_id, out, expected_sha=verify_receipt.sha256 if verify_receipt else None
        )
    else:
        receipt = z.execute(
            source_root,
            out,
            request.case_id,
            verify_only=verify_receipt is not None,
            expected_receipt_sha256=verify_receipt.sha256 if verify_receipt else None,
        )
        report = json.loads((out / "result.json").read_bytes())
        result = dict(
            receipt=dict(
                identity_kind=kind, sha256=receipt["receipt_sha256"], relative_name="receipt.json"
            ),
            source_kind="exact_local_pdf_and_reviewed_transcription",
            source_sha256=report["protected_model"]["source_transcription_sha256"],
            source_pdf_sha256=report["protected_model"]["source_pdf_sha256"],
            execution_scope="generated_controller_native_fixed_speed_pmsm",
            native_interval_count=receipt["new_native_intervals"],
            source_clock_period_s=report["protected_model"]["protocol"]["period_s"],
            protected_model_sha256=report["protected_model_sha256"],
            actual_case_count=1,
            status=(
                "scoped_integrity_passed"
                if request.case_id == "12000-500-1.0-oracle"
                else "expected_counterexample_retained"
            ),
            generated_model_sha256=report["generated_model_sha256"],
            trace_sha256=report["trace_sha256"],
            source_delay_compatible=report["independent_scheduled_replay"][
                "source_delay_compatible"
            ],
            issued_clip_count=report["independent_scheduled_replay"]["issued_clip_count"],
            source_eq25_max_disagreement_A=report["native_source_summary"]["nominal_eq25_diff_a"],
            closed_loop_admission="not_evaluated_by_this_profile",
        )
    return dict(
        schema="oeal.reviewed-paper-study-reference/1",
        doi=request.doi,
        study_id=request.study_id,
        case_id=request.case_id,
        verified_by_new_execution=verify_receipt is not None,
        result=result,
        b1_acceptance="not_evaluated",
        publication_acceptance="not_evaluated_by_execution_reference",
        scientific_acceptance="not_evaluated",
        hardware_acceptance="not_evaluated",
    )


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--doi", required=True)
    parser.add_argument("--study-id", required=True)
    parser.add_argument("--case-id", required=True)
    parser.add_argument("--source-root", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--verify-receipt", nargs=2, metavar=("IDENTITY_KIND", "SHA256"))
    a = parser.parse_args(argv)
    try:
        result = execute(
            Request(a.doi, a.study_id, a.case_id),
            source_root=a.source_root,
            output=a.output,
            verify_receipt=DigestRef(*a.verify_receipt) if a.verify_receipt else None,
        )
    except (OSError, ValueError, RuntimeError, ImportError) as exc:
        parser.exit(1, f"{exc}\n")
    print(json.dumps(result, sort_keys=True, allow_nan=False))


if __name__ == "__main__":
    main()

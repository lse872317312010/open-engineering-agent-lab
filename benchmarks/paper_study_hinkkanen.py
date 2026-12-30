"""Explicit Hinkkanen protected native design replay, using existing confirmation and solver."""

import contextlib
import hashlib
import json
import re
import sys
import tempfile
from pathlib import Path

from oeal.ir import document_hash

DOI = "10.1109/tia.2015.2495288"
STUDY = "hinkkanen_syrm_eq24_native_v1"
CASES = ("design4", "design2")
ROOT = Path(__file__).resolve().parents[1]
SOURCE = "db93b60b9c6fe358ef5c7179306bfffb79c4bde50e99acf7792d527e7b0f08f6"
QUEUE_SHA = "02303c8c8a098cd0a0bceaf7242f2b7ed279ac9e2985a704af9d4cbfcd9b2c51"
SHA = re.compile(r"[0-9a-f]{64}\Z")
FIXTURES = tuple(
    "examples/paper/" + topic + "-discovery.json"
    for topic in ("hu", "motor-control", "drive-control", "drive-observers")
)
PINS = {
    "benchmarks/reproduce_hinkkanen.py": (
        "3dc8b4f7d663060b778ab0bf6c809beb006173f8f361d34ce8e44af4261866e3"
    ),
    "benchmarks/hinkkanen_reference.py": (
        "23f7b1603aeac56680687f0ea66b03593343cf4bd6dfbad1d45f63edd1fb5345"
    ),
    "benchmarks/hinkkanen_review.py": (
        "ed6b449723619883408f716ebf343622834f64388ba61b3c07c3e72454c9687d"
    ),
    "benchmarks/paper_replay_evidence.py": (
        "4185df947322847f3b66cce6e120e3b69497a1ad3e0cf298a1effb95f783cfd3"
    ),
    "benchmarks/reproduce_hu_fscd.py": (
        "92d883adc68f6a95b42f2d6163d2b899f574b616df1c7a27f431df3e50542093"
    ),
    "src/oeal/hinkkanen_confirmation.py": (
        "fe786be4cc43251f6291110c620484a9c0a4cf149a9d5cf183d1bdf95dd7e72f"
    ),
    "src/oeal/paper_confirmation.py": (
        "02ed8e6836dc372c40ab9dcef1999895eed448655268e894b2f913a0bf2576b6"
    ),
    "src/oeal/paper_queue.py": ("5147c68387193eff6b2d0992f9bcb7ff096669fc8e75da0ca0df935ae31b0a64"),
    "src/oeal/algorithm_model.py": (
        "4b626f9d96cc4f3763f6da2e11defc82e1c9fd8143d8a8885c1410b8c85d5984"
    ),
    "src/oeal/paper_source.py": (
        "811d0f1593726687daa9f559574795ba95f64f44ab8a6fd6c6318df3b4c4b078"
    ),
    "src/oeal/paper_pipeline.py": (
        "4e517c93a3de18e58a0d8cc53195eaa4ccc6805dbb43c35316697e168a0bb40f"
    ),
    "src/oeal/studies.py": ("c0c80073b5129969ac97cd3183b1d0db48ccac006130e5cc3c24a4951c194414"),
    "src/oeal/multiphysics.py": (
        "093bd7a0374a262343661903f5908a4833d64a8906ba0d7c24ae35df684cbcae"
    ),
    "src/oeal/transforms.py": ("2200ae16d249f61928be4ab471d24d10a01e60d900bc72f2744061f5164e47b0"),
    "src/oeal/models/pmsm.py": ("494ca5dd0bfeb062340ed3f2d67f814ad6afdd3f65e3fa44fcf35eb05e0e404f"),
    "src/oeal/cli.py": ("3b0d536ec8074756825fbd51cdf9aafbb316e38a409486def44541bdac402b79"),
    "src/oeal/agent_tools.py": ("9f20ec66ae574d41f795ca1800579849fdb3c209563667c9bab6aa4db619f1ce"),
    "src/oeal/ir.py": ("cd48428285886634162285207235cc74f1ee97beb807a164664359f28302f54b"),
    "src/oeal/model_view.py": ("a1234a7dd493a6bf59e43db647b50089b5b01fff52509dcb24a0b098bb240432"),
    "examples/paper/hinkkanen_syrm.md": (
        "db93b60b9c6fe358ef5c7179306bfffb79c4bde50e99acf7792d527e7b0f08f6"
    ),
    "examples/paper/hu-discovery.json": (
        "cc097966d70af51bc91afb56fd6213d5c6c3cdac59d3e20c9fb7bf31f05b1535"
    ),
    "examples/paper/motor-control-discovery.json": (
        "72f18792754e880912e1d0042455bcd34eebeb2479cf1766423b0b0b6b402663"
    ),
    "examples/paper/drive-control-discovery.json": (
        "be7f6f596f908fcff344a2ac95976906d5218f12d1c4a732f84b3895f85f4000"
    ),
    "examples/paper/drive-observers-discovery.json": (
        "8e41160ac4d6410a0a68bd03ffba0b1ff2608fc6d7dfe3e316daefaee6457b62"
    ),
}


def require(value, reason):
    if not value:
        raise ValueError(reason)


def _read(root, relative):
    path = root / relative
    require(
        path.resolve() == path
        and path.is_relative_to(root)
        and path.is_file()
        and not path.is_symlink()
        and path.stat().st_size <= 5_000_000,
        "linked, oversized or missing Hinkkanen artifact",
    )
    return path.read_bytes()


def _digest(raw):
    return hashlib.sha256(raw).hexdigest()


def _json(root, relative):
    def unique(pairs):
        obj = {}
        for k, v in pairs:
            require(k not in obj, "duplicate Hinkkanen JSON key")
            obj[k] = v
        return obj

    return json.loads(_read(root, relative), object_pairs_hook=unique)


def _pin_sources(bench, review):
    require(
        Path(bench.__file__).resolve() == ROOT / "benchmarks/reproduce_hinkkanen.py"
        and Path(review.__file__).resolve() == ROOT / "benchmarks/hinkkanen_review.py",
        "Hinkkanen executed module path differs",
    )
    for relative, sha in PINS.items():
        require(
            _digest(_read(ROOT, relative)) == sha,
            "reviewed Hinkkanen dependency/source hash differs: " + relative,
        )
    # Use the existing source reader/confirmation profile; no raw original PDF
    # is admitted. These are the reviewed bundled transcription and metadata.
    require(bench.SOURCE == SOURCE, "Hinkkanen source profile identity differs")


def _queue(root):
    from oeal.paper_queue import load_batches, write_queue

    out = root / "queue.json"
    write_queue(out, load_batches([ROOT / f for f in FIXTURES]))
    require(_digest(out.read_bytes()) == QUEUE_SHA, "reviewed Hinkkanen queue differs")
    return out


def _expected(design, evidence):
    prefix = f"d{design}/"
    try:
        digest = evidence["ledger_object_sha256"]
        conf = evidence["settings"]["confirmation"]["ledger_object_sha256"]
        table_conf = evidence["settings"]["table_confirmation"]["ledger_object_sha256"]
    except (KeyError, TypeError) as exc:
        raise ValueError("incomplete Hinkkanen ledger bindings") from exc
    require(
        all(isinstance(x, str) and SHA.fullmatch(x) for x in (digest, conf, table_conf)),
        "invalid Hinkkanen ledger identities",
    )
    runs = ("nominal", "printed", "half", "double") if design == 4 else ("nominal", "printed")
    extra = (
        ("printed_exact", "target", "old_angle", "no_delay") if design == 4 else ("printed_exact",)
    )
    expected = {
        "queue.json",
        prefix + "evidence.json",
        prefix + "view.json",
        prefix + f"ledger/{digest}.json",
    }
    for case in runs:
        for member in (
            "source.json",
            "spec.json",
            "model.json",
            "sequence.json",
            "run/receipt.json",
            "run/trace.csv",
        ):
            expected.add(prefix + case + "/" + member)
    for name in (*runs, *extra):
        expected.add(prefix + "streams/" + name + ".csv")
    for parent, key in ((prefix, conf), (prefix + "table/", table_conf)):
        for member in (
            "source.json",
            "spec.json",
            "model.json",
            "confirmation/confirmation.json",
            "confirmation/independent-cases.csv",
            "confirmation/trace.csv",
            f"confirmation/ledger/{key}.json",
        ):
            expected.add(parent + member)
    return expected


def _evidence(root, design, review, expected_sha):
    from benchmarks.paper_study import _tree

    prefix = f"d{design}/"
    require(
        _digest(_read(root, "queue.json")) == QUEUE_SHA, "Hinkkanen metadata queue identity differs"
    )
    raw = _json(root, prefix + "evidence.json")
    require(type(raw) is dict, "invalid Hinkkanen evidence record")
    digest = raw.get("ledger_object_sha256")
    require(
        isinstance(digest, str)
        and SHA.fullmatch(digest)
        and (expected_sha is None or digest == expected_sha),
        "protected Hinkkanen ledger identity differs",
    )
    tree = _tree(root, _expected(design, raw), label="Hinkkanen")
    # Existing independent confirmation re-verifier + controller/native trace
    # binding checks all scoped models, clocks, units, receipts and stop cases.
    record = review.verify_design(root, design)
    require(
        record["ledger_object_sha256"] == digest
        and record["evidence_level"] == "model_simulated"
        and record["closed_loop_admission"] == "blocked"
        and record["full_paper_admission"] == "blocked"
        and record["scientific_acceptance"] == "not_evaluated",
        "Hinkkanen evidence scope differs",
    )
    settings = record["settings"]
    checks = record["checks"]
    require(
        isinstance(checks, dict)
        and checks
        and all(type(x) is bool for x in checks.values())
        and record["status"]
        == ("component_checks_passed" if all(checks.values()) else "component_checks_failed")
        and settings["period_s"] == 0.0005
        and settings["pm_flux_wb"] == 0
        and settings["pole_pairs"] == 2
        and settings["electrical_rad_s"] == 2 * 3.141592653589793 * 200,
        "Hinkkanen source protocol/check status differs",
    )
    confirmations = {}
    for label in ("confirmation", "table_confirmation"):
        c = settings[label]
        require(
            c["profile"] == "hinkkanen-syrm-eq24"
            and c["source_sha256"] == SOURCE
            and c["model_confirmation"] == "confirmed_scoped_recurrence"
            and c["scientific_acceptance"] == "not_evaluated",
            "Hinkkanen model confirmation status differs",
        )
        confirmations[label] = dict(
            model_sha256=c["model_sha256"],
            source_manifest_sha256=c["source_manifest_sha256"],
            ledger_object_sha256=c["ledger_object_sha256"],
            model_confirmation=c["model_confirmation"],
        )
    cases = []
    for name, value in record["runs"].items():
        stream = record["streams"][name]
        count = stream["rows"]
        require(
            count == 321 and value["receipt"]["ticks"] == count,
            "Hinkkanen actual endpoint sample count differs",
        )
        cases.append(
            dict(
                case=name,
                current_samples=count,
                native_intervals=count - 1,
                source_clock_period_s=settings["period_s"],
                sample_semantics=stream["sample_semantics"],
                generated_model_sha256=value["receipt"]["generated_model_sha256"],
                controller_trace_sha256=value["receipt"]["trace_sha256"],
                native_stream_sha256=stream["csv_sha256"],
                max_current_error_a=value["max_current_error_a"],
                fine_error_a=value["fine_error_a"],
                lq_actual_h=value["lq_actual_h"],
                lq_estimate_h=value["lq_estimate_h"],
            )
        )
    fault_rows = []
    for name in ("old_angle", "no_delay") if design == 4 else ():
        stream = record["streams"][name]
        require(stream["rows"] == 45, "Hinkkanen timing-negative sample count differs")
        fault_rows.append(
            dict(
                case=name,
                recorded_samples=stream["rows"],
                native_stream_sha256=stream["csv_sha256"],
                independent_eq32_error_a=record["runs"]["nominal"][name + "_error_a"],
                expected_negative_retained=checks["reject_" + name],
            )
        )
    failed = sorted(k for k, v in checks.items() if not v)
    expected_negative = design == 2 and failed == ["appendix_b"]
    return dict(
        receipt=dict(
            identity_kind="ledger_object_sha256",
            sha256=digest,
            relative_name=prefix + f"ledger/{digest}.json",
        ),
        artifact_inventory_sha256=document_hash(tree),
        artifact_count=len(tree),
        source_kind="reviewed_bundled_aalto_transcription_not_original_pdf",
        source_sha256=SOURCE,
        source_pdf_sha256=None,
        source_queue_sha256=QUEUE_SHA,
        execution_scope="generated_controller_native_fixed_speed_unsaturated_syrm",
        status=record["status"],
        actual_case_count=len(cases),
        native_interval_count=sum(x["native_intervals"] for x in cases),
        source_clock_period_s=settings["period_s"],
        design=design,
        initial_current_and_held_voltage="zero",
        physical_hold="one-period stationary voltage, next-angle issue, no bus/PWM model",
        cases=cases,
        timing_negative_streams=fault_rows,
        confirmations=confirmations,
        component_checks=checks,
        failed_checks=failed,
        expected_design2_appendix_b_negative_retained=expected_negative,
        appendix_b_max_discrepancy_pu=settings["appendix"]["max_discrepancy_pu"],
        model_view_sha256=tree[prefix + "view.json"]["sha256"],
        closed_loop_admission=record["closed_loop_admission"],
    ), tree


def execute(case, output, expected_sha=None):
    """Run one fixed existing source design and optionally verify an exact prior ledger."""
    require(case in CASES, "unregistered Hinkkanen design")
    require(
        expected_sha is None or isinstance(expected_sha, str) and SHA.fullmatch(expected_sha),
        "previously trusted Hinkkanen ledger SHA-256 required",
    )
    # Explicit dependency, no fallback or substitute model.
    try:
        import scipy
    except ImportError as exc:
        raise ValueError("Hinkkanen requires SciPy; no fallback native plant") from exc
    import numpy as np

    from benchmarks import hinkkanen_review as review
    from benchmarks import reproduce_hinkkanen as bench

    _pin_sources(bench, review)
    output = Path(output).absolute()
    require(
        output.parent.resolve() == output.parent
        and output.parent.is_dir()
        and not output.is_symlink(),
        "invalid or linked Hinkkanen output location",
    )
    if expected_sha is None:
        require(not output.exists(), "fresh Hinkkanen output required")
    else:
        require(
            output.resolve() == output and output.is_dir(), "Hinkkanen existing output required"
        )
    design = int(case[-1])
    old, old_tree = (
        _evidence(output, design, review, expected_sha) if expected_sha else (None, None)
    )
    with tempfile.TemporaryDirectory(dir=output.parent) as tmp:
        stage = Path(tmp) / "result"
        stage.mkdir()
        queue = _queue(stage)
        with contextlib.redirect_stdout(sys.stderr):
            status = bench.run(stage / f"d{design}", queue, design)
        fresh, tree = _evidence(stage, design, review, expected_sha)
        require(
            status == int(fresh["status"] != "component_checks_passed"),
            "Hinkkanen native result status differs",
        )
        if expected_sha:
            require(
                fresh == old and tree == old_tree,
                "Hinkkanen fresh execution differs from recorded artifacts",
            )
            reread, reread_tree = _evidence(output, design, review, expected_sha)
            require(
                reread == old and reread_tree == old_tree,
                "Hinkkanen recorded evidence changed during verification",
            )
        else:
            require(not output.exists() and not output.is_symlink(), "output must remain fresh")
            stage.rename(output)
    return fresh | {
        "reviewed_implementation_sha256": dict(PINS),
        "execution_environment": dict(
            python=sys.version.split()[0], numpy=np.__version__, scipy=scipy.__version__
        ),
    }

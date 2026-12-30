"""Actual Zhang Eq10 receipt-to-StudyTools/B1 binding preflight; not a solver."""

import argparse
import copy
import csv
import io
import json
import math
import tempfile
from pathlib import Path

from jsonschema.exceptions import ValidationError

from benchmarks import frontier_zhang_flywheel as z
from oeal import studies
from oeal.foc_io import COLUMNS
from oeal.ir import document_hash, validate_document
from oeal.metrics import current_step_metrics
from oeal.study_tools import StudyTools
from tools.workbench.paper_fcs_evidence import _artifact
from tools.workbench.paper_lc_evidence import _digest, _file, require
from tools.workbench.paper_zhang_evidence import COLS, DOI, load_zhang_projection

ROOT = Path(__file__).resolve().parents[1]
# A local receipt verifier must not make the read-only catalog a simulation dependency.
REVIEWED_ENTRY = {
    "doi": DOI,
    "input_policy": "operator_local",
    "entrypoint": {
        "path": "benchmarks/frontier_zhang_flywheel.py",
        "sha256": "c8e43ecc89c8c854e68709fa911977aa676bf642bef3913dea0b602701da8096",
    },
}
PROFILE = "native_generated_fixed_speed_v1"
CASES = ("12000-500-1.0-oracle", "12000-1000-1.0-oracle", "12000-500-1.0-no_delay")
CURRENT_COLUMNS = ["time_s", "id_a", "iq_a"]
BINDING = {
    # Only exact measured/recorded or source-derived columns. Never invent a
    # complete native_foc_v1 stream by filling absent quantities with zeros.
    "time_s": "time_s",
    "id_a": "id",
    "iq_a": "iq",
    "id_reference_a": "ref_d",
    "iq_reference_a": "ref_q",
}
ABSENT = (
    "mechanical_speed_rad_s",
    "mechanical_angle_rad",
    "vd_v",
    "vq_v",
    "duty_a",
    "duty_b",
    "duty_c",
)


def _rejection(fn, expected=None):
    """Record actual negative contract result, never turn it into acceptance."""
    try:
        fn()
    except (ValueError, ValidationError) as exc:
        msg = exc.message if isinstance(exc, ValidationError) else str(exc)
        if expected is not None and expected not in msg:
            raise ValueError("unexpected StudyTools guard result") from exc
        return dict(rejected=True, error=msg)
    raise ValueError("expected StudyTools contract rejection did not occur")


def _rows(root, receipt_sha, case):
    """Re-read selected actual bytes after canonical panel verifies whole run."""
    p = load_zhang_projection(root, receipt_sha, case, REVIEWED_ENTRY)
    receipt_raw = _file(root, "receipt.json").read_bytes()
    require(_digest(receipt_raw) == receipt_sha, "Zhang receipt changed during binding")
    receipt = json.loads(receipt_raw)
    raw = _artifact(root, "trace.csv", receipt["artifacts"]["trace.csv"])
    reader = csv.DictReader(io.StringIO(raw.decode(), newline=""), strict=True)
    require(reader.fieldnames == COLS, "Zhang source trace field identity differs")
    rows = [r for r in reader if r["case"] == case]
    require(len(rows) == p["count"] == z.N, "Zhang selected native interval count differs")
    return p, rows


def _streams(rows, period):
    """Legitimate SI control-sample subset and separately aligned actual endpoint."""
    sample = [[float(r["time_s"]), float(r["id"]), float(r["iq"])] for r in rows]
    last = rows[-1]
    endpoint = [(len(rows)) * period, float(last["id_next"]), float(last["iq_next"])]
    # Both streams retain real sample positions; endpoint has no fabricated
    # new command, duty or controller state. This is not SimulationResult.
    a = studies.stream(CURRENT_COLUMNS, sample, "solver_samples")
    b = studies.stream(CURRENT_COLUMNS, [*sample, endpoint], "solver_samples")
    return a, b


def preflight(root, receipt_sha, case):
    """Actual negative study compatibility evidence, no new simulation."""
    require(case in CASES, "unreviewed Zhang preflight case")
    root = Path(root).absolute()
    p, rows = _rows(root, receipt_sha, case)
    desc = p["desc"]
    period = desc["period_s"]
    count = len(rows)
    require(period == z.T and count == z.N, "Zhang source model clock differs")
    require(
        set(desc["inputs"]) == {"i_d", "i_q", "r_d", "r_q"}
        and set(desc["outputs"]) == {"u_d", "u_q"},
        "Zhang generated port identity differs",
    )
    sample, endpoint = _streams(rows, period)
    goal = json.loads((ROOT / "examples/studies/native_foc_v1.json").read_text())
    validate_document(goal)
    require(goal["model"]["profile"] == "native_foc_v1", "baseline profile differs")
    # Real protected host, sample-period profile and callback-gain admission
    # guards; StudyTools creates only a disposable local ledger for this check.
    with tempfile.TemporaryDirectory() as tmp:
        tools = StudyTools(goal, Path(tmp) / "ledger")
        reject_gain = _rejection(
            lambda: tools.propose_change({"controller_model_sha256": p["model_sha"]}),
            "only declared, allowlisted control gains may change",
        )
    unknown = copy.deepcopy(goal)
    unknown["model"]["profile"] = PROFILE
    reject_profile = _rejection(lambda: validate_document(unknown))
    require(
        PROFILE not in studies.REGISTRY, "experimental generated profile unexpectedly registered"
    )
    # Explicitly a clock-aligned diagnostic clone of the host goal,
    # not an actual new protected experiment or candidate approval.
    clock = copy.deepcopy(goal)
    clock["settings"].update(
        {
            "duration_s": dict(value=count * period, unit="s"),
            "control_period_s": dict(value=period, unit="s"),
            "integration_step_s": dict(value=period / 12, unit="s"),
            "step_time_s": dict(value=z.STEPS[0] * period, unit="s"),
        }
    )
    validate_document(clock)

    def fragment(s):
        return dict(streams={"control": s}, primary_stream="control")

    reject_sample = _rejection(
        lambda: studies.recompute(clock, fragment(sample)), "complete protected experiment"
    )
    reject_endpoint = _rejection(
        lambda: studies.recompute(clock, fragment(endpoint)), "native FOC control columns mismatch"
    )
    reject_b1 = _rejection(
        lambda: current_step_metrics(
            endpoint["samples"], z.STEPS[0] * period, -6.0, z.VDC / math.sqrt(3)
        ),
        "expected finite FOC trace with 13 columns",
    )
    # Exact recorded shape shows why 'fixing' this by filling zero command
    # columns or changing duration would silently violate protected semantics.
    first = rows[0]
    initial = math.hypot(float(first["applied_alpha"]), float(first["applied_beta"]))
    require(initial > 0.0, "Zhang preloaded nonzero source fixture hold not retained")
    first_epoch = int(first["loaded_epoch"])
    expected_epoch = 0 if case.endswith("no_delay") else -1
    require(first_epoch == expected_epoch, "Zhang recorded first applied epoch differs")
    refs = [float(r["ref_q"]) for r in rows]
    steps = [(i, value) for i, value in enumerate(refs) if i == 0 or value != refs[i - 1]]
    mismatch = sum(q != (0.0 if i < z.STEPS[0] else -6.0) for i, q in enumerate(refs))
    require(len(steps) == 5 and mismatch == 400, "Zhang source reference schedule changed")
    # Distinguish source clocks from B1 (one step and zero initial hold).
    return dict(
        schema="oeal.zhang.study-preflight/1",
        doi=DOI,
        case=case,
        recorded_artifacts=dict(
            receipt_sha256=receipt_sha,
            generated_sha256=p["model_sha"],
            source_pdf_sha256=p["source_sha"],
            transcription_sha256=p["trans_sha"],
            trace_sha256=p["trace_sha"],
        ),
        generated_model=dict(
            id=desc["id"],
            period_s=period,
            inputs=desc["inputs"],
            outputs=desc["outputs"],
            states=desc["states"],
            updates=desc["updates"],
        ),
        existing_host=dict(
            profile=goal["model"]["profile"],
            goal_sha256=document_hash(goal),
            protected_settings=studies.resolved_settings(goal),
            registered_control_columns=COLUMNS,
            proposed_profile_registered=False,
        ),
        scope="source-bound fixed-speed code projection; current samples and actual endpoint only",
        actual=dict(
            recorded_sample_and_reference_fields=BINDING,
            not_directly_recorded=ABSENT,
            issued_clipped_flag="recorded issued command, not actual held-voltage clip",
            first_applied_alpha_beta_V=[
                float(first["applied_alpha"]),
                float(first["applied_beta"]),
            ],
            first_applied_magnitude_V=initial,
            loaded_epoch=first_epoch,
            reference_transitions=[dict(tick=i, time_s=i * period, q_A=q) for i, q in steps],
            mismatched_ticks_vs_first_step_held_B1=mismatch,
            sampled_current_count=len(sample["samples"]),
            endpoint_current_count=len(endpoint["samples"]),
            source_tick_s=period,
            last_recorded_sample_s=float(rows[-1]["time_s"]),
            actual_endpoint_s=endpoint["samples"][-1][0],
            source_clip_count=p["item"]["clip_count"],
            native_eq25_disagreement_A=p["item"]["nominal_eq25_diff_a"],
            sample_stream_sha256=document_hash(sample),
            endpoint_stream_sha256=document_hash(endpoint),
        ),
        rejected=dict(
            unregistered_profile=reject_profile,
            arbitrary_gain_proposal=reject_gain,
            missing_endpoint=reject_sample,
            missing_foc_columns=reject_endpoint,
            b1_current_step_metric=reject_b1,
        ),
        missing_binding=[
            "Versioned allowlisted generated-controller profile, "
            "with exact source/model/confirmation identities.",
            "Fixed electrical speed contract, not a free mechanical state or original B1 plant.",
            "Full source reference schedule; no replacement with single B1 step.",
            "Explicit issued/loaded/active voltage epochs and nonzero preloaded initial word.",
            "Bare feedback output versus fixture feedforward; "
            "issued clipping versus applied limits.",
            "Complete endpoint and actual recorded/explicitly derived native signal provenance.",
            "Same fixed-speed plant, clock and schedule for independent reference and baseline.",
            "A separate scheduled-reference evaluation, not existing single-step B1 acceptance.",
        ],
        closed_loop_admission="blocked_unregistered_generated_profile",
        b1_acceptance="not_evaluated",
        scientific_acceptance="not_evaluated",
        hardware_acceptance="not_evaluated",
    )


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--evidence", type=Path, required=True)
    parser.add_argument("--receipt-sha256", required=True)
    parser.add_argument("--case", choices=CASES, default=CASES[0])
    a = parser.parse_args(argv)
    print(
        json.dumps(preflight(a.evidence, a.receipt_sha256, a.case), sort_keys=True, allow_nan=False)
    )


if __name__ == "__main__":
    main()

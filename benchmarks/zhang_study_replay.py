"""Allowlisted source-bound scheduled-current replay study, not the B1 FOC host."""

import argparse
import csv
import io
import json
import math
from dataclasses import asdict, dataclass
from pathlib import Path
from types import MappingProxyType

from benchmarks import frontier_zhang_flywheel as z
from oeal.ir import document_hash
from oeal.scheduled_current import CurrentReference, scheduled_current_metrics
from oeal.studies import stream
from tools.workbench.paper_fcs_evidence import _artifact
from tools.workbench.paper_lc_evidence import _digest, _file
from tools.workbench.paper_zhang_evidence import COLS, load_zhang_projection

PROFILE = "zhang_eq10_scheduled_fixed_speed_v1"
SCHEDULE = ((0, 0.0), (100, -6.0), (350, -12.0), (600, -6.0), (850, 0.0))


@dataclass(frozen=True)
class Protocol:
    rpm: int
    gain: int
    mode: str
    delay_samples: int
    expected_source_delay_samples: int = 1
    period_s: float = z.T
    intervals: int = z.N
    integration_substeps: int = 12
    reference_schedule: tuple = SCHEDULE
    dc_bus_v: float = z.VDC
    resistance_ohm: float = z.R
    inductance_h: float = z.L
    pm_flux_wb: float = z.PSI
    pole_pairs: int = 1
    phase_convention: str = "issue-angle stationary voltage hold"


REGISTRY = MappingProxyType(
    {
        "12000-500-1.0-oracle": Protocol(12000, 500, "oracle", 1),
        "12000-1000-1.0-oracle": Protocol(12000, 1000, "oracle", 1),
        "12000-500-1.0-no_delay": Protocol(12000, 500, "no_delay", 0),
    }
)


def require(condition, message):
    if not condition:
        raise ValueError(message)


def _rows(root, receipt_sha, case):
    projection = load_zhang_projection(
        root,
        receipt_sha,
        case,
        {
            "doi": z.DOI,
            "input_policy": "operator_local",
            "entrypoint": {
                "path": "benchmarks/frontier_zhang_flywheel.py",
                "sha256": "c8e43ecc89c8c854e68709fa911977aa676bf642bef3913dea0b602701da8096",
            },
        },
    )
    raw = _file(root, "receipt.json").read_bytes()
    require(_digest(raw) == receipt_sha, "receipt changed during replay")
    receipt = json.loads(raw)
    data = _artifact(root, "trace.csv", receipt["artifacts"]["trace.csv"])
    reader = csv.DictReader(io.StringIO(data.decode(), newline=""), strict=True)
    require(reader.fieldnames == COLS, "source trace fields differ")
    return projection, [r for r in reader if r["case"] == case]


def evaluate_case(case, rows):
    """Independent verification of one typed known archived case, no new native solver."""
    require(case in REGISTRY, "unregistered scheduled replay case")
    p = REGISTRY[case]
    require(len(rows) == p.intervals, "incomplete scheduled replay clock")
    w = p.rpm * math.tau / 60
    dt = p.period_s
    _, b, c = z.terms(w)
    ff = -c / b
    pending = z.independent_word(ff, -w * dt)
    preloaded = pending
    old_e = old_u = reference_e = reference_u = current = reference_current = 0j
    reference_pending = pending
    actual = [[0.0, 0.0, 0.0]]
    ref_samples = []
    issued = []
    residual = loop = controller = 0.0
    clips = 0
    for k, row in enumerate(rows):

        def pair(a, b, row=row):
            return complex(float(row[a]), float(row[b]))

        ref = pair("ref_d", "ref_q")
        observed = pair("id", "iq")
        voltage = pair("issued_d", "issued_q")
        applied = pair("applied_alpha", "applied_beta")
        end = pair("id_next", "iq_next")
        recorded_reference = pair("id_exact", "iq_exact")
        angle = float(row["issue_angle"])
        clip = float(row["clipped"])
        t = k * dt
        epoch = k - p.delay_samples
        require(
            row["case"] == case
            and int(row["tick"]) == k
            and float(row["time_s"]) == t
            and angle == w * t
            and int(row["loaded_epoch"]) == epoch
            and ref == z.request(k)
            and observed == current
            and clip in (0, 1)
            and all(
                math.isfinite(v)
                for x in (ref, observed, voltage, applied, end, recorded_reference)
                for v in (x.real, x.imag)
            ),
            "scheduled clock/reference/current/epoch mismatch",
        )
        # Independent complex recurrence already used by the source benchmark.
        u = z.ref_controller(ref - observed, old_e, old_u, w, p.gain, p.inductance_h)
        old_e, old_u = ref - observed, u
        err = abs(voltage - ff - u)
        require(err <= 1e-9, "issued feedback/controller mismatch")
        controller = max(controller, err)
        nxt = z.independent_word(voltage, angle)
        expected_clip = abs(nxt - voltage * complex(math.cos(angle), math.sin(angle))) > 1e-9
        require(clip == int(expected_clip), "issued clip mismatch")
        clips += int(clip)
        old = nxt if p.delay_samples == 0 else pending
        require(abs(applied - old) <= 1e-10, "loaded stationary word mismatch")
        exact = z.exact_hold(observed, w, t, applied)
        err = abs(end - exact)
        require(err <= 1e-6, "native endpoint disagrees with independent stationary solution")
        residual = max(residual, err)
        # Separate closed independent recurrence; never compare a state only
        # against itself via the same native numerical integrator.
        ru = z.ref_controller(
            ref - reference_current, reference_e, reference_u, w, p.gain, p.inductance_h
        )
        reference_e, reference_u = ref - reference_current, ru
        reference_next = z.independent_word(ru + ff, angle)
        reference_current = z.exact_hold(
            reference_current,
            w,
            t,
            reference_next if p.delay_samples == 0 else reference_pending,
        )
        require(
            abs(reference_current - recorded_reference) <= 1e-9,
            "recorded independent endpoint differs",
        )
        loop = max(loop, abs(reference_current - end))
        actual.append([(k + 1) * dt, end.real, end.imag])
        ref_samples.append([t, ref.real, ref.imag])
        issued.append(
            [t, voltage.real, voltage.imag, applied.real, applied.imag, angle, epoch, int(clip)]
        )
        pending, current, reference_pending = nxt, end, reference_next
    segments = scheduled_current_metrics(
        actual,
        period_s=dt,
        intervals=p.intervals,
        schedule=tuple(CurrentReference(k, 0.0, q) for k, q in p.reference_schedule),
    )
    current_stream = stream(["time_s", "id_a", "iq_a"], actual, "solver_samples")
    reference_stream = stream(
        ["time_s", "id_reference_a", "iq_reference_a"], ref_samples, "solver_samples"
    )
    return dict(
        protocol=asdict(p),
        current_samples=len(actual),
        reference_samples=len(ref_samples),
        final_current_A=actual[-1][1:],
        initial_preloaded_candidate_alpha_beta_V=[preloaded.real, preloaded.imag],
        initial_applied_alpha_beta_V=issued[0][3:5],
        initial_loaded_epoch=issued[0][6],
        source_delay_compatible=p.delay_samples == p.expected_source_delay_samples,
        issued_clip_count=clips,
        independent_controller_max_error_V=controller,
        same_word_endpoint_max_error_A=residual,
        independent_closed_replay_max_error_A=loop,
        segments=segments,
        current_stream_sha256=document_hash(current_stream),
        reference_stream_sha256=document_hash(reference_stream),
        issued_applied_stream_sha256=document_hash(
            dict(
                columns=[
                    "time_s",
                    "issued_d_v",
                    "issued_q_v",
                    "applied_alpha_v",
                    "applied_beta_v",
                    "issue_angle_rad",
                    "loaded_epoch",
                    "issued_clipped",
                ],
                units=["s", "V", "V", "V", "V", "rad", "1", "1"],
                samples=issued,
                sample_semantics="interval_records",
            )
        ),
        conditional_fixture_feedforward_dq_V=[ff.real, ff.imag],
        issued_voltage_provenance="recorded issued dq includes conditional fixture feedforward",
        bare_feedback_provenance="derived issued minus fixture feedforward, independently checked",
        duty_provenance="absent from archive",
    )


class ScheduledReplayStudy:
    """Protect exact profile, source/receipt and case; only replay, no tuning or callbacks."""

    def __init__(self, root, source_pdf, receipt_sha256, case):
        require(case in REGISTRY, "unregistered scheduled replay case")
        self._root = Path(root)
        self._source = Path(source_pdf)
        self._receipt = receipt_sha256
        self._case = case

    def inspect_model(self):
        return dict(
            profile=PROFILE,
            case=self._case,
            protocol=asdict(REGISTRY[self._case]),
            source_doi=z.DOI,
            source_pdf_sha256=z.PDF_SHA,
            source_transcription_sha256=z.TRANS_SHA,
            protected_receipt_sha256=self._receipt,
        )

    def run_experiment(self):
        raw = z.pinned(self._source, z.PDF_SHA)
        require(raw.startswith(b"%PDF-") and len(raw) == 8311142, "invalid exact source PDF")
        projection, rows = _rows(self._root, self._receipt, self._case)
        result = evaluate_case(self._case, rows)
        require(
            result["issued_clip_count"] == projection["item"]["clip_count"],
            "source replay clip summary mismatch",
        )
        # Exact identities and numerical result only; no private filesystem paths.
        return dict(
            schema="oeal.scheduled-current-replay/1",
            protected_model=self.inspect_model(),
            protected_model_sha256=document_hash(self.inspect_model()),
            generated_model_sha256=projection["model_sha"],
            trace_sha256=projection["trace_sha"],
            replay=result,
            source_eq25_max_disagreement_A=projection["item"]["nominal_eq25_diff_a"],
            historical_source_gates_changed=False,
            evidence_scope="authenticated native fixed-speed archive; independent recurrence audit",
            author_eso_verified=False,
            physical_duty_recorded=False,
            full_mechanical_state_recorded=False,
            b1_acceptance="not_evaluated",
            scientific_acceptance=False,
            hardware_acceptance=False,
        )

    def verify_change(self, result):
        """Protected re-read and recompute; not trusting caller metrics or result digests."""
        require(
            document_hash(result) == document_hash(self.run_experiment()),
            "scheduled replay result differs from protected evidence",
        )
        return dict(
            replay_integrity_verified=True,
            b1_acceptance="not_evaluated",
            scientific_acceptance=False,
            hardware_acceptance=False,
        )


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--evidence", type=Path, required=True)
    parser.add_argument("--source-pdf", type=Path, required=True)
    parser.add_argument("--receipt-sha256", required=True)
    parser.add_argument("--case", choices=REGISTRY, default=next(iter(REGISTRY)))
    a = parser.parse_args(argv)
    study = ScheduledReplayStudy(a.evidence, a.source_pdf, a.receipt_sha256, a.case)
    print(json.dumps(study.run_experiment(), sort_keys=True, allow_nan=False))


if __name__ == "__main__":
    main()

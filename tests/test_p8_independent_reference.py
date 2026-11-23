"""Verify independent reference lineage and coverage-aware error decisions."""
import hashlib
import json
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

import numpy as np

sys.path.insert(0, str(Path(__file__).parents[1] / "benchmarks"))
from p8_evaluate_independent_reference import (  # noqa: E402
    METRICS,
    UNSPECIFIED_PHASE,
    check_reference_source,
    read_phase_alignment,
    score_reference,
)


class IndependentReferenceTest(unittest.TestCase):
    def test_reused_source_is_rejected_even_when_the_export_hash_changes(self):
        metadata = {"model_id": "motor", "pole_pairs": 2, "dq_convention": "dq",
                    "phase_sequence": "abc", "temperature_c": 20, "upstream_npz_sha256": "a" * 64}
        fit = {"source_manifests": {"train": {"metadata": metadata, "source_csv_sha256": "b" * 64}}}
        reference = {
            "metadata": metadata | {"reference_kind": "fem",
                                    "torque_convention": "electromagnetic_total_Nm"},
            "source_csv_sha256": "c" * 64, "source_torque_included": True,
        }
        with self.assertRaisesRegex(ValueError, "reuses a recorded"):
            check_reference_source(reference, fit)
        reference["metadata"]["upstream_npz_sha256"] = "d" * 64
        reference["metadata"]["temperature_c"] = 50
        self.assertEqual(check_reference_source(reference, fit), "different")
        reference["metadata"]["phase_sequence"] = "acb"
        with self.assertRaisesRegex(ValueError, "phase_sequence"):
            check_reference_source(reference, fit)

    def test_reduced_reference_cannot_reuse_the_fit_acquisition(self):
        metadata = {"model_id": "motor", "pole_pairs": 2, "dq_convention": "dq",
                    "phase_sequence": "abc", "temperature_c": 20,
                    "acquisition_csv_sha256": "a" * 64}
        fit = {"source_manifests": {"train": {"metadata": metadata, "source_csv_sha256": "b" * 64}}}
        reference = {
            "metadata": metadata | {"reference_kind": "measured",
                                    "torque_convention": "electromagnetic_total_Nm"},
            "source_csv_sha256": "c" * 64, "source_torque_included": True,
        }
        with self.assertRaisesRegex(ValueError, "reuses a recorded"):
            check_reference_source(reference, fit)

    def test_phase_alignment_is_frozen_to_one_unknown_source_and_reference(self):
        metadata = {"model_id": "motor", "pole_pairs": 2, "dq_convention": "dq",
                    "phase_sequence": UNSPECIFIED_PHASE, "temperature_c": 20}
        fit = {"source_manifests": {"train": {"metadata": metadata, "source_csv_sha256": "b" * 64}}}
        reference = {
            "metadata": metadata | {"reference_kind": "measured", "phase_sequence": "abc",
                                    "torque_convention": "electromagnetic_total_Nm"},
            "source_csv_sha256": "c" * 64, "source_torque_included": True,
        }
        identity = {"fit_summary_sha256": "d" * 64, "reference_sha256": "e" * 64}
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "alignment.json"
            path.write_text(json.dumps(identity | {
                "fit_phase_sequence": UNSPECIFIED_PHASE, "reference_phase_sequence": "abc",
                "rotor_d_axis_evidence": "record A", "positive_q_torque_evidence": "record B",
            }))
            protocol = {"phase_alignment_sha256": hashlib.sha256(path.read_bytes()).hexdigest()}
            receipt = read_phase_alignment(path, protocol, identity)
            with self.assertRaisesRegex(ValueError, "different fit or reference"):
                read_phase_alignment(path, protocol, identity | {"reference_sha256": "f" * 64})
            with self.assertRaisesRegex(ValueError, "frozen reference protocol"):
                read_phase_alignment(None, protocol, identity)
        with self.assertRaisesRegex(ValueError, "phase_sequence"):
            check_reference_source(reference, fit)
        self.assertEqual(check_reference_source(reference, fit, receipt), "matched")
        metadata["phase_sequence"] = "acb"
        with self.assertRaisesRegex(ValueError, "phase_sequence"):
            check_reference_source(reference, fit, receipt | {"fit_phase_sequence": "acb"})

    def test_outside_points_are_never_evaluated_and_fail_coverage(self):
        current = np.array([0j, 1j, 2j, 3j])
        flux = 1 + current
        torque = 3 * np.imag(current * flux.conj())
        seen = []

        def forward(query):
            seen.extend(query)
            return 1 + query

        limits = dict.fromkeys(METRICS, 0.1)
        hull = SimpleNamespace(contains=lambda values: np.abs(values) <= 2)
        report, arrays = score_reference(
            forward, hull, current, flux, torque, 2, {"flux_wb": 1.0, "torque_nm": 1.0}, limits,
        )
        np.testing.assert_array_equal(seen, current[:3])
        np.testing.assert_array_equal(arrays["inside_current_training_hull"], [1, 1, 1, 0])
        np.testing.assert_allclose(arrays["predicted_torque_nm"][:3], [0, 3, 6])
        self.assertTrue(np.isnan(arrays["predicted_torque_nm"][-1]))
        self.assertEqual(report["errors_on_covered"]["torque_nm"]["rmse"], 0)
        self.assertTrue(all(report["checks"][metric] for metric in METRICS))
        self.assertFalse(report["passed"])

    def test_instrument_intervals_can_block_a_nominal_pass(self):
        current = np.array([0j, 1j])
        report, _ = score_reference(
            lambda i: np.ones(i.shape), SimpleNamespace(contains=lambda i: np.ones(i.shape, bool)),
            current, np.array([0.92, 0.96]), np.array([0.0, 3.0]), 2,
            {"flux_wb": 1.0, "torque_nm": 1.0}, dict.fromkeys(METRICS, 0.1),
            instrument_bounds={"flux_wb": 0.03, "torque_nm": 0.02},
        )
        self.assertTrue(report["checks"]["flux_max_wb"])
        self.assertFalse(report["checks"]["flux_max_wb_with_instrument_bound"])
        interval = report["instrument_error_intervals"]["flux_wb"]
        self.assertAlmostEqual(interval["upper"]["max"], 0.11)
        self.assertAlmostEqual(interval["lower"]["max"], 0.05)
        self.assertFalse(report["passed"])

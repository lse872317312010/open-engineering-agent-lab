"""Verify independent reference lineage and coverage-aware error decisions."""
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace

import numpy as np

sys.path.insert(0, str(Path(__file__).parents[1] / "benchmarks"))
from p8_evaluate_independent_reference import (  # noqa: E402
    METRICS,
    check_reference_source,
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

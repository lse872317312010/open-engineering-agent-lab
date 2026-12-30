"""Actual read-only Zhang source receipt versus protected StudyTools contract."""

import os
import unittest
from pathlib import Path

from benchmarks import zhang_study_preflight as p


class ZhangStudyPreflightUnitTests(unittest.TestCase):
    def test_pinned_entry_matches_read_only_catalog(self):
        from oeal.paper_experiments import catalog

        row = catalog(doi=p.DOI)["entries"][0]
        self.assertEqual(row["doi"], p.REVIEWED_ENTRY["doi"])
        self.assertEqual(row["input_policy"], p.REVIEWED_ENTRY["input_policy"])
        for key, value in p.REVIEWED_ENTRY["entrypoint"].items():
            self.assertEqual(row["entrypoint"][key], value)

    def test_unknown_case_rejects_before_reading(self):
        with self.assertRaisesRegex(ValueError, "unreviewed"):
            p.preflight(Path("/nonexistent"), "0" * 64, "wrong")

    def test_experimental_profile_is_not_registered(self):
        self.assertNotIn(p.PROFILE, p.studies.REGISTRY)
        self.assertIn("native_foc_v1", p.studies.REGISTRY)


@unittest.skipUnless(os.getenv("OEAL_ZHANG_PREFLIGHT_ROOT"), "real Zhang receipt fixture required")
class ZhangStudyPreflightActualTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.root = Path(os.environ["OEAL_ZHANG_PREFLIGHT_ROOT"])
        cls.sha = os.environ["OEAL_ZHANG_PREFLIGHT_SHA256"]

    def run_audit(self, case):
        return p.preflight(self.root, self.sha, case)

    def test_actual_oracle_clock_and_registered_guards(self):
        a = self.run_audit(p.CASES[0])
        self.assertEqual(a, self.run_audit(p.CASES[0]))
        self.assertEqual(a["actual"]["sampled_current_count"], 1000)
        self.assertEqual(a["actual"]["endpoint_current_count"], 1001)
        self.assertEqual(a["actual"]["actual_endpoint_s"], 0.2)
        self.assertEqual(a["actual"]["last_recorded_sample_s"], 0.1998)
        self.assertAlmostEqual(a["actual"]["first_applied_magnitude_V"], 114.05324394732145)
        self.assertEqual(a["actual"]["mismatched_ticks_vs_first_step_held_B1"], 400)
        self.assertEqual(len(a["actual"]["reference_transitions"]), 5)
        self.assertTrue(all(r["rejected"] for r in a["rejected"].values()))
        self.assertEqual(a["b1_acceptance"], "not_evaluated")
        self.assertEqual(a["closed_loop_admission"], "blocked_unregistered_generated_profile")
        self.assertIn("duty_a", a["actual"]["not_directly_recorded"])

    def test_actual_saturation_and_delay_negatives_are_preserved(self):
        high = self.run_audit(p.CASES[1])
        wrong = self.run_audit(p.CASES[2])
        self.assertEqual(high["actual"]["source_clip_count"], 4)
        self.assertGreater(high["actual"]["native_eq25_disagreement_A"], 0.9)
        self.assertEqual(wrong["actual"]["loaded_epoch"], 0)
        self.assertGreater(wrong["actual"]["native_eq25_disagreement_A"], 4)
        self.assertEqual(high["b1_acceptance"], "not_evaluated")
        self.assertEqual(wrong["b1_acceptance"], "not_evaluated")

    def test_untrusted_receipt_fails(self):
        with self.assertRaisesRegex(ValueError, "receipt identity"):
            p.preflight(self.root, "0" * 64, p.CASES[0])

"""Offline tests of the independent He component and unchanged admission gate."""

import copy
import math
import tempfile
import unittest
from pathlib import Path

from benchmarks.he_zoh_binding import CITATION, SOURCE, T, coefficients, probe, project, sample
from oeal.agent_tools import record_ledger_object
from oeal.paper_confirmation import confirm_generated
from oeal.paper_pipeline import generate_algorithm, run_generated
from oeal.paper_source import ingest_source


class HeZohBinding(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = ingest_source(SOURCE, citation=CITATION, source_kind="transcription")
        cls.model, cls.sequence, cls.record = probe(cls.source)

    def test_component(self):
        self.assertEqual(len(self.record["trace"]["samples"]), 81)
        self.assertEqual(self.record["status"], "component_checks_passed")
        self.assertLess(self.record["metrics"]["native_error_a"], 1e-9)
        self.assertLess(self.record["metrics"]["composition_error_a"], 1e-12)
        self.assertEqual(self.record["metrics"]["replay_error_a"], 0)

    def test_preserved_negatives(self):
        self.assertGreater(self.record["metrics"]["printed_composition_error_a"], 1e-3)
        self.assertGreater(self.record["metrics"]["printed_sign_error_a"], 1)
        self.assertLess(min(row[-1] for row in self.record["trace"]["samples"]), 0)

    def test_domain(self):
        for w, h in [(1e8, T), (float("nan"), T), (0, T * 2)]:
            with self.assertRaises(ValueError):
                coefficients(w, h)

    def test_zero_speed(self):
        z = sample(1 + 2j, 10 + 0j, 0, T)
        self.assertAlmostEqual(z["Bi"], 0)
        self.assertEqual(z["Ci"], 0)
        self.assertAlmostEqual(z["Br"], (1 - math.exp(-.64 * T / .0055)) / .64)

    def test_existing_confirmation_rejects(self):
        self.assertEqual(self.record["closed_loop_admission"], "blocked")
        self.assertEqual(self.record["scientific_acceptance"], "not_evaluated")
        with self.assertRaises(ValueError):
            confirm_generated(self.model, self.source)
        with self.assertRaises(ValueError):
            confirm_generated(self.model, self.source, profile="he-zoh-corrected")

    def test_generated_tamper_rejects(self):
        model = copy.deepcopy(self.model)
        model["scientific_acceptance"] = "passed"
        with self.assertRaises(ValueError):
            run_generated(model, self.source, self.sequence)
        spec = copy.deepcopy(self.model["specification"])
        spec["equations"][0]["anchor"]["sha256"] = "0" * 64
        with self.assertRaises(ValueError):
            generate_algorithm(spec, self.source)

    def test_view_ledger_rejects_modified_result(self):
        with tempfile.TemporaryDirectory() as root:
            ledger = Path(root)
            digest = record_ledger_object(ledger, self.record)
            view = project(ledger, self.record)
            self.assertEqual(digest, view["ledger_object_sha256"])
            bad = copy.deepcopy(self.record)
            bad["metrics"]["native_error_a"] = 1
            with self.assertRaises(ValueError):
                project(ledger, bad)


if __name__ == "__main__":
    unittest.main()

"""Frozen-frame inverse correction, negatives, and no admission."""

import copy
import unittest

from benchmarks.jiang_inverse_binding import DOI, LQ, SOURCE, H, R, probe
from oeal.paper_confirmation import confirm_generated
from oeal.paper_pipeline import generate_algorithm, run_generated
from oeal.paper_source import ingest_source


class JiangInverseBinding(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = ingest_source(SOURCE, citation=DOI, source_kind="transcription")
        cls.doc, cls.seq, cls.r = probe(cls.source)

    def test_component_and_native_mismatch(self):
        self.assertEqual(self.r["status"], "corrected_component_passed")
        self.assertLess(self.r["metrics"]["corrected_euler_error_a"], 1e-12)
        self.assertAlmostEqual(self.r["metrics"]["literal_euler_error_a"], 2 * R * H / LQ)
        self.assertGreater(self.r["metrics"]["native_error_a"], .1)
        self.assertEqual(self.r["metrics"]["replay_error_v"], 0)
        self.assertGreater(self.r["metrics"]["min_voltage_margin_v"], 0)

    def test_equal_axis_hides_error(self):
        for row in self.r["trace"]["samples"][1::2]:
            self.assertAlmostEqual(row[9], row[7])
            self.assertAlmostEqual(row[10], row[8])
            self.assertAlmostEqual(row[16], 0)
        for row in self.r["trace"]["samples"][::2]:
            self.assertAlmostEqual(row[10] - row[8], -2 * R)

    def test_no_admission_and_tamper(self):
        self.assertEqual(self.r["closed_loop_admission"], "blocked")
        self.assertEqual(self.r["scientific_acceptance"], "not_evaluated")
        with self.assertRaises(ValueError):
            confirm_generated(self.doc, self.source)
        bad = copy.deepcopy(self.doc)
        bad["scientific_acceptance"] = "passed"
        with self.assertRaises(ValueError):
            run_generated(bad, self.source, self.seq)
        s = copy.deepcopy(self.doc["specification"])
        s["equations"][1]["anchor"]["sha256"] = "0" * 64
        with self.assertRaises(ValueError):
            generate_algorithm(s, self.source)

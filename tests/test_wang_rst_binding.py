"""Source-bound RST timing and voltage-limited experimental fixture tests."""

import copy
import math
import unittest

from benchmarks.wang_rst_binding import DOI, SOURCE, P, coefficients, probe, specification
from oeal.paper_confirmation import confirm_generated
from oeal.paper_pipeline import generate_algorithm, run_generated
from oeal.paper_source import ingest_source


class WangRSTBinding(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = ingest_source(SOURCE, citation=DOI, source_kind="transcription")
        cls.cases = {(hz, design):probe(cls.source, hz, design)
                     for hz in (50, 200) for design in (1, 2)}

    def test_all_four_native_cases(self):
        for key, (_, _, r) in self.cases.items():
            with self.subTest(key=key):
                self.assertEqual(r["status"], "bounded_fixture_passed")
                self.assertEqual(r["rows"], 300)
                self.assertLess(r["metrics"]["native_error_a"], 1e-7)
                self.assertLess(r["metrics"]["reduced_error_a"], 1e-7)
                self.assertGreater(r["metrics"]["ocr_negative_error_a"], .01)
                self.assertEqual(r["metrics"]["replay_error_v"], 0)
                self.assertGreater(r["metrics"]["voltage_margin_v"], 0)
                self.assertLess(r["metrics"]["bezout_error"], 1e-12)

    def test_exact_two_tick_delay(self):
        for _, _, evidence in self.cases.values():
            trace = evidence["trace"]
            rows = [dict(zip(trace["columns"], row, strict=True)) for row in trace["samples"]]
            self.assertAlmostEqual(rows[10]["native_q_a"], 0, places=9)
            self.assertAlmostEqual(rows[11]["native_q_a"], 0, places=9)
            self.assertAlmostEqual(rows[12]["native_q_a"], 6 * (1 - P)**3, places=9)
            self.assertAlmostEqual(rows[11]["applied_alpha_v"],
                (complex(rows[10]["total_d_v"], rows[10]["total_q_v"]) * 
                 complex(math.cos(10 * .0001 * math.tau * evidence["electrical_hz"]),
                         math.sin(10 * .0001 * math.tau * evidence["electrical_hz"]))).real)

    def test_headroom_failures(self):
        for hz in (50, 200):
            _, seq, r = probe(self.source, hz, 1, 48.)
            self.assertEqual(r["status"], "blocked_equilibrium_voltage")
            self.assertGreater(r["required_equilibrium_v"], r["limit_v"])
            self.assertEqual(seq["inputs"], [])
        _, seq, r = probe(self.source, 50, 1, 60.)
        self.assertEqual(r["status"], "blocked_command_voltage")
        self.assertEqual(r["rejected_tick"], len(seq["inputs"]))
        self.assertGreater(r["required_command_v"], r["limit_v"])

    def test_scope_and_anchors(self):
        model, sequence, r = self.cases[(50, 1)]
        self.assertEqual(r["closed_loop_admission"], "blocked")
        self.assertEqual(r["scientific_acceptance"], "not_evaluated")
        with self.assertRaises(ValueError):
            confirm_generated(model, self.source)
        bad = copy.deepcopy(model)
        bad["scientific_acceptance"] = "passed"
        with self.assertRaises(ValueError):
            run_generated(bad, self.source, sequence)
        s = specification(self.source, 50, 1)
        s["equations"][0]["anchor"]["sha256"] = "0" * 64
        with self.assertRaises(ValueError):
            generate_algorithm(s, self.source)
        with self.assertRaises(ValueError):
            coefficients(100, 1)
        with self.assertRaises(ValueError):
            probe(self.source, 50, 2, float("nan"))

if __name__ == "__main__":
    unittest.main()

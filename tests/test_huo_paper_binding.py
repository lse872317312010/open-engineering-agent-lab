"""Source-bound Huo arithmetic/timing witnesses, not admission tests."""

import math
import unittest

from benchmarks.huo_paper_binding import normalized_tan, probe, pwm_cycle


class HuoPaperBindingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report = probe()

    def test_q_error_printed_axis_differs(self):
        first, second, third, _ = self.report["equation_cases"]
        self.assertEqual(first["outputs"]["eq_axis"], 0.)
        self.assertAlmostEqual(first["outputs"]["iq2_axis"], .4)
        self.assertAlmostEqual(first["outputs"]["iq2_literal"], .4 + .5*math.tan(.4))
        self.assertEqual(second["outputs"]["eq_axis"], 0.)
        self.assertNotEqual(second["outputs"]["eq_axis"], second["outputs"]["eq_literal"])
        self.assertEqual(third["outputs"]["eq_literal"], 0.)
        self.assertNotEqual(third["outputs"]["eq_axis"], 0.)

    def test_gain_bound_is_not_implied_by_gain_range(self):
        cases = self.report["gain_cases"]
        self.assertEqual(cases[1]["gain"], 2.)
        self.assertGreater(cases[1]["delta"], cases[1]["bound"])
        self.assertFalse(cases[1]["satisfies_bound"])
        self.assertTrue(cases[2]["satisfies_bound"])
        self.assertFalse(cases[-1]["toward_reference"])
        for invalid in (math.nan, math.pi/2, -math.pi/2, 2.):
            with self.assertRaises(ValueError):
                normalized_tan(invalid)

    def test_first_hit_and_missing_event(self):
        pwm = self.report["pwm"]
        self.assertEqual(len(pwm["ordinary"]["edges"]), 6)
        self.assertEqual(pwm["first_hit"]["edges"], [[15, 1], [73, 0]])
        self.assertEqual(pwm["missed"]["hits"], [[90, 1]])
        self.assertEqual(pwm["missed"]["edges"], [])
        self.assertEqual(pwm["extrema_carriers"], 2401)
        with self.assertRaises(ValueError):
            pwm_cycle({0: 0})
        with self.assertRaises(ValueError):
            pwm_cycle({1: 10})

    def test_scope_and_source(self):
        self.assertEqual(self.report["source_status"], "full_source_obtained")
        self.assertFalse(self.report["source_verified_this_run"])
        self.assertIsNone(self.report["pdf_verification"])
        self.assertEqual(len(self.report["source_anchors"]), 6)
        self.assertEqual(self.report["closed_loop_admission"], "blocked")
        self.assertEqual(self.report["scientific_acceptance"], "not_evaluated")
        self.assertEqual(self.report["source_manifest"]["source_kind"], "transcription")


if __name__ == "__main__":
    unittest.main()

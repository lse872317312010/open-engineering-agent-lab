"""Related public patent checks; the journal article remains unverified."""

import math
import unittest

from benchmarks.huo_patent_reconstruction import normalized_tan, probe


class HuoPatentWitnessTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report = probe()

    def test_independent_claim_branches(self):
        self.assertEqual(len(self.report["cases"]), 12)
        first = self.report["cases"][0]
        self.assertEqual(first["error_d_a"], 0)
        self.assertEqual(first["error_q_a"], .4)
        self.assertAlmostEqual(first["literal_prediction_a"][1], .2)
        self.assertAlmostEqual(first["axis_prediction_a"][1], .2 + .25 * math.tan(.4))
        equal = [r for r in self.report["cases"] if r["error_d_a"] == r["error_q_a"]]
        self.assertTrue(all(r["q_branch_difference_a"] == 0 for r in equal))

    def test_native_midpoints_and_scope(self):
        for row in self.report["cases"]:
            self.assertLess(math.dist(row["native_midpoint_a"], row["independent_exact_a"]), 1e-10)
        self.assertEqual(self.report["paper_status"], "blocked_full_source")
        self.assertEqual(self.report["closed_loop_admission"], "blocked")
        self.assertEqual(self.report["scientific_acceptance"], "not_evaluated")

    def test_normalization_guard(self):
        for invalid in (float("nan"), math.pi / 2, -math.pi / 2, 2.0):
            with self.assertRaises(ValueError):
                normalized_tan(invalid)


if __name__ == "__main__":
    unittest.main()

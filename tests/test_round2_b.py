"""Regression tests for independent B-paper alternatives, not scientific acceptance."""

import importlib.util
import math
import unittest

from benchmarks.round2_b import dong, huo, jiang, lan


class Round2BTests(unittest.TestCase):
    def check_scope(self, report):
        self.assertEqual(report["closed_loop_admission"], "blocked")
        self.assertEqual(report["scientific_acceptance"], "not_evaluated")

    def test_huo_conditional_uniform_bound(self):
        report = huo()
        self.check_scope(report)
        cases = report["uniform_cases"]
        self.assertEqual(len(cases), 6)
        for case in cases:
            e = case["E"]
            self.assertAlmostEqual(case["g_max"], 2 * e / math.tan(e), places=14)
            self.assertLessEqual(case["maximum_grid_violation"], 1e-12)
            self.assertGreater(case["endpoint_1pct_excess_violation"], 0)
        guards = report["conditional_guard_cases"]
        self.assertEqual(sum(row.get("status") == "rejected_outside_domain" for row in guards), 2)
        self.assertTrue(any(row.get("raw_abs_error", 0.) > abs(row["z"]) for row in guards))

    @unittest.skipUnless(
        importlib.util.find_spec("scipy"), "optional SciPy matrix-exponential oracle",
    )
    def test_jiang_exact_alternative_and_model_mismatch(self):
        report = jiang()
        self.check_scope(report)
        self.assertEqual(len(report["cases"]), 18)
        self.assertEqual(report["feasible_case_count"], 16)
        self.assertEqual(sum(not row["synthetic_bus_feasible"] for row in report["cases"]), 2)
        maxima = report["maxima"]
        self.assertGreater(maxima["printed_error_a"], 0.6)
        self.assertGreater(maxima["axis_corrected_euler_error_a"], 0.5)
        self.assertLess(maxima["independent_exact_hold_error_a"], 3e-9)
        self.assertGreater(maxima["exact_parameter_mismatch_error_a"], 0.3)

    def test_dong_restricted_vs_six_with_negative_dwell(self):
        report = dong()
        self.check_scope(report)
        limited, full = report["restricted"], report["all_six"]
        for result in (limited, full):
            self.assertEqual(len(result["rows"]), 300)
            self.assertGreater(result["lower_clip_count"], 0)
            self.assertGreater(result["upper_clip_count"], 0)
            self.assertTrue(all(0 <= row["dwell"] <= 1e-4 for row in result["rows"]))
            self.assertTrue(any(row["printed_minus_corrected_numeric"] > .1
                                for row in result["rows"]))
        self.assertAlmostEqual(limited["mean_first_count"], 3.03)
        self.assertEqual(full["mean_first_count"], 6)
        self.assertAlmostEqual(limited["rms_error"], full["rms_error"], places=9)
        self.assertTrue(math.isfinite(limited["rms_error"]))

    def test_lan_derivative_literal_mismatch_and_high_frequency_bias(self):
        report = lan()
        self.check_scope(report)
        cases = report["cases"]
        for case in cases:
            self.assertAlmostEqual(case["exact"], case["derived"], places=14)
            self.assertAlmostEqual(case["finite_difference"], case["exact"], places=7)
        self.assertGreater(abs(cases[5]["printed_html"] - cases[5]["exact"]), .1)
        self.assertEqual(len(report["regression"]), 18)
        nominal = [r for r in report["regression"] if r["case"] == "matched"]
        self.assertTrue(all(abs(r["bias_us"]) < 1e-10 for r in nominal))
        high = [r for r in report["regression"] if r["f0"] > 1000]
        self.assertGreater(max(abs(r["bias_us"]) for r in high), 1)


if __name__ == "__main__":
    unittest.main()

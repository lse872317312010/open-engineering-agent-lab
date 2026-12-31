"""Focused Dong source and conditional selector controls."""

import math
import os
import unittest
from pathlib import Path

from benchmarks import dong_dynamic_display_scope as d


class DongDynamicTest(unittest.TestCase):
    def test_source_branch_literal_vs_absolute(self):
        e = 500*math.tau/60
        self.assertEqual(d.branch_gate(e, 1), "full_first_whole_hold")
        self.assertEqual(d.branch_gate(-e, 1), "three_first_then_second")
        self.assertEqual(d.branch_gate(-e, 1, True), "full_first_whole_hold")
        self.assertEqual(d.branch_gate(1., 1), "source_unassigned_equality")
        self.assertEqual(d.branch_gate(1., 0), "full_first_whole_hold")
        with self.assertRaises(ValueError):
            d.branch_gate(float("nan"), 1)

    def test_native_first_selection(self):
        r = d.native_scope()
        self.assertEqual(len(r), 12)
        self.assertEqual(sum(x.get("case_distinct_holds", 0) for x in r), 8)
        self.assertEqual(sum(x["local_euler_cost_excess_A"]>1e-10 for x in r), 6)
        self.assertLess(max(x["native_reference_max_A"] for x in r), 1e-8)
        self.assertTrue(all(x["full_first"]==3 for x in r))
        self.assertTrue(all(x["local_whole_first_endpoint_error_A"]
                            > x["full_whole_first_endpoint_error_A"]
                            for x in r if x["local_euler_cost_excess_A"]>1e-10))

    def test_wrong_source(self):
        with self.assertRaises(ValueError):
            d.source(Path(__file__).resolve())

    def test_exact_source_display(self):
        p=os.environ.get("OEAL_DONG_DYNAMIC_PDF")
        if not p:
            self.skipTest("exact source not supplied")
        try:
            import fitz  # noqa: F401
            from PIL import Image  # noqa: F401
        except ImportError:
            self.skipTest("optional source image decoders absent")
        r=d.run(Path(p))
        self.assertFalse(r["original_numerical_acceptance"])
        self.assertFalse(r["hardware_acceptance"])
        for x in r["fig13"][::2]:
            self.assertTrue(x["broad_10_percent_left_censored"])
            self.assertLess(x["median_10_90_display_rise_ms"][1],25)
            self.assertLess(x["conservative_change_interval"][0],500)
            self.assertGreater(x["conservative_change_interval"][1],500)
        for x in r["fig14"][1::2]:
            self.assertLess(x["conservative_change_interval"][0],-2)
            self.assertGreater(x["conservative_change_interval"][1],0)
        self.assertTrue(all(x["printed_rounding_intersects_endpoint"] for x in r["fig15"]))
        self.assertFalse(r["fig15"][0]["printed_rounding_intersects_width"])
        self.assertFalse(r["source_counts"]["actual_sample_period_known"])


if __name__=="__main__":
    unittest.main()

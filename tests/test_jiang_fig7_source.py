"""Focused source interval and independent single-hold tests."""
import os
import unittest
from pathlib import Path

from benchmarks import jiang_fig7_source as s


class JiangFig7Test(unittest.TestCase):
    def test_gap_no_interpolation_and_axis(self):
        self.assertIsNone(s.visible_interval([(210, 200, 211, 200)], 60))
        r = s.visible_interval([(192.48, 139.68, 385.2, 234.54)], 50)
        self.assertLess(r[0], 5.0)
        self.assertGreater(r[1], 5.0)

    def test_conditional_equilibrium(self):
        x = s.equilibrium(15, "standard", 12.5)
        self.assertEqual(x["status"], "conditional_native_single_hold")
        self.assertLess(x["native_endpoint_error_A"], 1e-8)
        self.assertLess(x["signed_eq13_A"][0], -3)
        y = s.equilibrium(15, "flux", 12.5)
        self.assertLess(abs(y["signed_eq13_A"][0]), .2)
        z = s.equilibrium(10, "standard", 12.5)
        self.assertEqual(z["status"], "conditional_equilibrium_not_admitted")
        with self.assertRaises(ValueError):
            s.equilibrium(0, "standard", 12.5)

    def test_source_wrong_path(self):
        with self.assertRaises(ValueError):
            s.source(Path(__file__).resolve())

    def test_exact_source_display(self):
        p = os.environ.get("OEAL_JIANG_FIG7_PDF")
        if not p:
            self.skipTest("exact source absent")
        try:
            import fitz  # noqa: F401
        except ImportError:
            self.skipTest("optional vector PDF reader absent")
        r = s.run(Path(p))
        self.assertEqual(len(r["conditional_rows"]), 54)
        self.assertEqual(sum(x["status"] == "conditional_native_single_hold"
                             for x in r["conditional_rows"]), 50)
        self.assertIsNone(r["vector_display"][0]["intervals_A"]["improved_d"])
        a = r["vector_display"][1]["intervals_A"]["conventional_d"]
        self.assertGreater(a[0], 3)
        self.assertLess(a[1], 4.5)
        c = next(x for x in r["conditional_rows"] if x["cr"] == 15
                 and x["conditional_q_A"] == 12.5 and x["mode"] == "standard")
        self.assertEqual(c["signed_visible_interval_match"], [False, False])
        self.assertEqual(c["reversed_visible_interval_match"], [True, False])
        self.assertFalse(r["source_accepted"])
        self.assertFalse(r["hardware_accepted"])


if __name__ == "__main__":
    unittest.main()

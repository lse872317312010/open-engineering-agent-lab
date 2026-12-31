"""Figure11 source vector identification and native conditional recurrence guards."""

import importlib.util
import os
import unittest

from benchmarks import hu_fig11_pattern_peaks as m


class Contract(unittest.TestCase):
    def test_native_guard_and_independent_reference(self):
        a = m.trial("dual", 0.4, 0.1)
        b = m.trial("dq", 0.4, 0.1)
        c = m.trial("ab", 0.4, 0.1)
        for case in (a, b, c):
            self.assertEqual(
                (case["samples"], case["native_holds"], case["first_new_word_epoch"]), (18, 34, 3)
            )
            self.assertEqual(case["first_response_sample"], 2)
            self.assertLess(case["max_native_analytic_A"], 1e-8)
            self.assertLess(case["max_independent_word_V"], 1e-6)
            self.assertGreater(case["voltage_margin_v"], 0)
        self.assertGreater(b["q_peak_A"], a["q_peak_A"])
        self.assertGreater(c["q_peak_A"], a["q_peak_A"])
        bad = m.trial("dual", 0.4, 0.1, wrong_epoch=True)
        self.assertEqual(bad["first_response_sample"], 1)
        self.assertGreater(bad["max_abs_d_A"], 0.2)
        self.assertLess(bad["q_peak_A"], a["q_peak_A"])
        for args in (("dq", 0.5, 0.1), ("bad", 0.4, 0.1), ("dual", 0.4, float("nan"))):
            with self.assertRaises(ValueError):
                m.trial(*args)
        with self.assertRaisesRegex(ValueError, "initial voltage"):
            m.trial("dual", 0.4, 0.1, bus=1.0)

    def test_interval_order(self):
        self.assertEqual(m.relation([1, 2], [2, 3]), "unresolved_overlap")
        self.assertEqual(m.relation([1, 2], [3, 4]), "constant_higher")
        self.assertEqual(m.relation([3, 4], [1, 2]), "constant_lower")

    @unittest.skipUnless(
        os.getenv("OEAL_HU_FIG11_PDF") and importlib.util.find_spec("fitz"),
        "exact private source and optional vector parser required",
    )
    def test_actual_source_and_conditional_branches(self):
        r = m.build(os.environ["OEAL_HU_FIG11_PDF"])
        self.assertEqual([len(r["source_peaks"][p]) for p in ("dual", "dq", "ab")], [4, 3, 3])
        for p in ("dq", "ab"):
            self.assertEqual(
                r["paired_peak_comparisons"]["0.3"][p]["source_1pt_order"], "unresolved_overlap"
            )
            self.assertEqual(
                r["paired_peak_comparisons"]["0.4"][p]["source_2pt_order"], "constant_higher"
            )
        for branches in r["native_conditional"].values():
            vals = [v for c in branches.values() for v in c.values()]
            self.assertEqual(len(vals), 10)
            self.assertEqual(sum(v["within_source_1pt"] for v in vals), 7)
            self.assertTrue(all(v["within_source_2pt"] for v in vals))
        self.assertFalse(r["scientific_acceptance"])
        self.assertFalse(r["hardware_acceptance"])
        with self.assertRaises(ValueError):
            m.source("/missing")


if __name__ == "__main__":
    unittest.main()

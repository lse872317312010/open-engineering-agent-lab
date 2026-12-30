import os
import unittest

from benchmarks import classic_zhu_pole_arc as m


class ZhuPoleArcTests(unittest.TestCase):
    def test_wrong_source(self):
        with self.assertRaises(ValueError):
            m.run(__file__)

    @unittest.skipUnless(os.getenv("OEAL_ZHU_PDF"), "exact source absent")
    def test_source_arc_phase_reversal(self):
        r = m.run(os.environ["OEAL_ZHU_PDF"])
        self.assertAlmostEqual(r["source_implied_k2"], 0.0241111111111112)
        self.assertEqual([len(a["eq4_internal_optima"]) for a in r["printed_table"]], [8, 2, 2])
        shifted, zero = r["rows"]
        self.assertEqual(
            [a["interval_overlap"] for a in shifted["records"]], [True] * 5 + [False] * 2
        )
        self.assertEqual([a["interval_overlap"] for a in zero["records"]], [True] + [False] * 6)
        self.assertFalse(zero["records"][1]["sign_compatible"])
        self.assertFalse(zero["records"][-1]["sign_compatible"])
        self.assertEqual(
            sum(a["generated_samples"] for row in r["rows"] for a in row["records"]), 2814
        )
        self.assertLess(max(row["max_compiler_difference_Nm"] for row in r["rows"]), 1e-14)
        self.assertLess(max(row["independent_integral_max_Nm"] for row in r["rows"]), 1e-14)
        self.assertFalse(r["hardware_acceptance"])

import os
import unittest

from benchmarks import classic_zhu_measured_fig2 as m


class ZhuMeasuredDisplayTests(unittest.TestCase):
    def test_wrong_source(self):
        with self.assertRaises(ValueError):
            m.run(__file__)

    @unittest.skipUnless(os.getenv("OEAL_ZHU_PDF"), "exact source absent")
    def test_exact_display_comparison(self):
        r = m.run(os.environ["OEAL_ZHU_PDF"])
        self.assertEqual(r["generated_samples"], 31)
        self.assertEqual(r["train_rank"], 3)
        self.assertLess(r["condition_number"], 3)
        for k, count, center, propagated in (
            ("training", 4, 4, 4),
            ("held_analytical", 5, 2, 5),
            ("held_measured", 11, 3, 7),
            ("held_FE", 11, 4, 9),
        ):
            self.assertEqual(len(r[k]), count)
            self.assertEqual(sum(a["center_in_source_box"] for a in r[k]), center)
            self.assertEqual(sum(a["propagated_box_overlap"] for a in r[k]), propagated)
        self.assertEqual(sum(a["source_box_overlap"] for a in r["measured_FE_pairs"]), 1)
        self.assertLess(r["max_compiler_difference_nm"], 1e-14)
        self.assertLess(r["independent_fit_coefficient_max_nm"], 1e-14)
        self.assertFalse(r["hardware_acceptance"])

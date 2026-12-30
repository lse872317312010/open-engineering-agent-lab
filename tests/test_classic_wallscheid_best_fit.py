import os
import unittest

from benchmarks import classic_wallscheid_best_fit as m


class WallscheidBestFitSourceTests(unittest.TestCase):
    def test_wrong_source(self):
        with self.assertRaises(ValueError):
            m.run(__file__)

    @unittest.skipUnless(os.getenv("OEAL_WALLSCHEID_PDF"), "exact source absent")
    def test_actual_original_display(self):
        r = m.run(os.environ["OEAL_WALLSCHEID_PDF"])
        rows = r["rows"]
        self.assertEqual(len(rows), 8)
        self.assertEqual(sum(a["display_columns"] for a in rows), 32000)
        self.assertGreater(min(a["coverage"] for a in rows), 0.998)
        self.assertGreater(min(a["redblue_orange_box_overlap_fraction"] for a in rows), 0.99)
        self.assertLess(max(a["reversed_redblue_orange_overlap_fraction"] for a in rows), 0.25)
        self.assertLess(max(a["refinement_l2_difference_pp"] for a in rows), 0.05)
        self.assertAlmostEqual(rows[3]["red_minus_blue_bias_C"], 0.566, places=3)
        self.assertAlmostEqual(rows[3]["orange_bias_C"], 0.567, places=3)
        self.assertGreater(rows[6]["orange_bias_interval_C"][0], 0.07)
        self.assertFalse(r["hardware_acceptance"])

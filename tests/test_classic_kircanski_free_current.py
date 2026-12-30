import os
import unittest

from benchmarks import classic_kircanski_free_current as m


class KircanskiFreeCurrentTests(unittest.TestCase):
    def test_wrong_source(self):
        with self.assertRaises(ValueError):
            m.run(__file__)

    @unittest.skipUnless(os.getenv("OEAL_KIRCANSKI_PDF"), "original source required")
    def test_original_display_holdouts(self):
        r = m.run(os.environ["OEAL_KIRCANSKI_PDF"])
        rows = r["rows"]
        self.assertEqual(len(rows), 5)
        self.assertEqual(sum(a["native_steps"] for a in rows), 120000)
        self.assertEqual([a["interval_overlap"] for a in rows], [True] * 3 + [False] * 2)
        self.assertTrue(rows[3]["training_corner_sampled_range_overlaps"])
        self.assertFalse(rows[4]["training_corner_sampled_range_overlaps"])
        self.assertGreater(rows[4]["source_current_A"], 2.5)
        self.assertLess(max(a["native_exact_max_rad_s"] for a in rows), 1e-8)
        for a in r["voltage_ratio_nonidentifiability"]:
            self.assertAlmostEqual(a["source_point_cap_A"], rows[-1]["source_current_A"], places=12)
            self.assertLess(a["literal_abs_cap_A"], 0)
            self.assertLess(a["signed_feasible_A"][0], a["signed_feasible_A"][1])
        self.assertFalse(r["hardware_acceptance"])

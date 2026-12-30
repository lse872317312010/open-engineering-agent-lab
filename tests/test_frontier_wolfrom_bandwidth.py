"""Wolfrom native mechanical response and exact operator-local source guard."""

import importlib.util
import os
import tempfile
import unittest
from pathlib import Path

import numpy as np

from benchmarks import frontier_wolfrom_bandwidth as w


class WolfromTests(unittest.TestCase):
    @unittest.skipUnless(importlib.util.find_spec("scipy"), "optional SciPy root solver")
    def test_native_mechanical_response(self):
        r=w.run()
        self.assertEqual(r["native_frequency_input_evaluations"],432)
        self.assertEqual(len(r["frequency_cases"]),18)
        self.assertLess(r["native_frequency_relative_reference_max"],1e-6)
        self.assertLess(r["native_crossing_max_rad_s"],1e-5)
        self.assertEqual(r["native_time_domain_ticks"],6144)
        self.assertTrue(r["undamped_singular_resonance_rejected"])
        self.assertLess(max(x["relative_peak_error"] for x in r["time_domain_cases"]),1e-5)
        for x in r["frequency_cases"]:
            self.assertLess(x["forward_first_down_cross_rad_s"],x["antiresonance_rad_s"])
            self.assertGreater(x["backward_high_side_down_cross_rad_s"],x["undamped_pole_rad_s"])
            self.assertAlmostEqual(x["backward_high_side_down_cross_rad_s"]/
                                   x["undamped_pole_rad_s"],np.sqrt(1+np.sqrt(2)),places=12)
        self.assertFalse(r["source_table2_actual_individual_inertias_confirmed"])
        self.assertFalse(r["source_observer_rerun"])
        self.assertFalse(r["hardware_acceptance"])
        self.assertFalse(r["safety_certification_claim"])

    def test_source_wrong_bytes_and_link(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"bad.pdf"
            with self.assertRaisesRegex(ValueError,"wrong size"):
                w.source(p)
            with p.open("wb") as f:
                f.truncate(1838339)
            with self.assertRaisesRegex(ValueError,"source PDF identity"):
                w.source(p)
            link=Path(d)/"link.pdf"
            link.symlink_to(p)
            with self.assertRaisesRegex(ValueError,"linked"):
                w.source(link)

    @unittest.skipUnless(os.getenv("OEAL_WOLFROM_PDF"),"operator-local exact PDF absent")
    def test_exact_source(self):
        w.source(os.environ["OEAL_WOLFROM_PDF"])


if __name__=="__main__":
    unittest.main()

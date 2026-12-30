import importlib.util
import math
import os
import unittest
from pathlib import Path

from benchmarks import frontier_wang_fps as w


class WangFPSTest(unittest.TestCase):
    def test_wrong_source_before_optional_import(self):
        with self.assertRaisesRegex(ValueError, "exact"):
            w.source(Path(__file__))

    def test_sector_and_invalid_domain(self):
        self.assertEqual(w.sector(0., 1.), math.pi/4)
        self.assertEqual(w.sector(-1., 0.), 3*math.pi/4)
        self.assertEqual(w.sector(0., -1.), 5*math.pi/4)
        self.assertEqual(w.sector(1., 0.), 7*math.pi/4)
        for a,b in ((0.,0.),(math.nan,1.),(1.,math.inf)):
            with self.assertRaises(ValueError):
                w.search(w.compiler(),a,b)

    def test_source_bound_math_and_negatives(self):
        r=w.math_audit(w.compiler())
        self.assertEqual(r["cost_evaluations"], 41120)
        self.assertLess(r["max_reference_v"], 1e-12)
        self.assertEqual(r["branches"]["fixed"]["above_resolution"], 0)
        self.assertGreater(r["branches"]["literal_mutating_base"]["max_error_rad"], .1)
        self.assertEqual(r["branches"]["literal_mutating_base"]["above_resolution"], 1028)
        self.assertGreater(r["reverse_without_sign_rad"], 3.)
        self.assertLessEqual(r["reverse_sign_corrected_rad"], w.STEP+1e-12)
        self.assertTrue(r["zero_rejected"])
        self.assertGreater(r["lyapunov"]["first_term_positive"], 0)
        self.assertGreater(r["lyapunov"]["vdot_positive"], 0)
        self.assertLess(r["lyapunov"]["surface_times_memory_gain_negative"], 0)
        self.assertAlmostEqual(r["wrapped_delta_rad"], .02)
        self.assertGreater(r["weak_emf_1mv_phase_rad"], .7)
        self.assertLess(r["strong_emf_1mv_phase_rad"], .002)

    @unittest.skipUnless(importlib.util.find_spec("numpy"), "native PMSM requires NumPy")
    def test_conditional_native(self):
        r=w.native(w.compiler())
        self.assertEqual(r["native_holds"], 640)
        self.assertEqual(len(r["rows"]), 8)
        for row in r["rows"]:
            self.assertLess(row["max_emf_reference_error_v"], 1e-12)
            self.assertLessEqual(row["maximum_aligned_phase_rad"], w.STEP+1e-12)
            self.assertGreater(row["maximum_stale_phase_rad"], .05)
            if row["rpm"]<0:
                self.assertGreater(row["maximum_unsigned_phase_rad"], 3.)

    @unittest.skipUnless(os.environ.get("OEAL_WANG_FPS_PDF"), "operator-local exact PDF required")
    def test_exact_source_table(self):
        r=w.source(os.environ["OEAL_WANG_FPS_PDF"])
        self.assertEqual(r["execution_us"], [6.12,101.61,61.26])
        self.assertAlmostEqual(r["sample_utilization_percent"][2],24.504)
        self.assertGreater(r["hypothetical_10khz_utilization_percent"][1],100)
        self.assertEqual(r["position_variance_rounding_agreement"], [True]*3)
        self.assertGreater(r["acceleration_20_vs_64_peak_difference_rad"],0.)


if __name__ == "__main__":
    unittest.main()

"""Lin conditional source stage, native convergence, epoch and split negatives."""

import unittest
from unittest.mock import patch

import numpy as np

from benchmarks import frontier_lin_hybrid_observer as mdl


class LinHYTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.r = mdl.replay()

    def test_source_and_domain(self):
        r = self.r
        self.assertFalse(r["source_pdf_bytes"])
        self.assertFalse(r["original_data"])
        self.assertFalse(r["original_closed_loop_acceptance"])
        self.assertFalse(r["independent_hardware_acceptance"])
        self.assertEqual(r["source_parameters"]["observer_bandwidth_rad_s"], 800)
        self.assertIn("NDA", r["original_data_gate"])
        with patch.object(mdl, "TEXT", mdl.TEXT + "altered"):
            with self.assertRaisesRegex(ValueError, "source note digest"):
                mdl.compile_primitives()
        with self.assertRaises(ValueError):
            mdl.nonlinear(np.zeros(4))
        with self.assertRaises(ValueError):
            mdl.nonlinear(np.array([0.05, 0, 0.05, 0]), 0.0)
        with self.assertRaises(ValueError):
            mdl.update(np.ones(4), np.ones(4), mdl.TS, "unknown")

    def test_native_and_generated(self):
        r = self.r
        self.assertEqual(r["native_unique_periods"], 1440)
        self.assertEqual(r["generated_probes"], 1080)
        self.assertLess(r["native_exact_max_A"], 0.0007)
        self.assertLess(r["native16_exact_max_A"], 0.00005)
        self.assertLess(r["native16_exact_max_A"], r["native_exact_max_A"] / 15)
        self.assertLess(r["compiled_flux_increment_max_abs_Wb"], 1e-12)
        self.assertLess(r["compiled_z2_increment_max_abs_V"], 1e-12)

    def test_split_cross_term(self):
        a = self.r["cross_term"]
        self.assertEqual(len(a), 4)
        self.assertGreater(a[0]["flux_full_hy_Wb"], 1e-4)
        self.assertGreater(a[0]["flux_hy_fine_Wb"], 50 * a[0]["flux_full_fine_Wb"])
        self.assertLess(
            a[-1]["flux_cross_term_residual_Wb"], a[0]["flux_cross_term_residual_Wb"] / 400
        )
        x = np.array([0.04, 0.02, 0.055, 2.0])
        z = np.zeros(4)
        np.testing.assert_array_equal(
            mdl.update(x, z, mdl.TS, "hy"), mdl.update(x, z, mdl.TS, "full")
        )

    def test_native_timing_negative(self):
        cases = self.r["cases"]
        self.assertEqual(len(cases), 96)
        self.assertEqual(sum(c["ticks"] for c in cases), 22944)
        self.assertEqual(sum(c["rejected"] for c in cases), 0)
        b = {
            (c["port"], c["method"]): c
            for c in cases
            if c["rpm"] == 20000 and c["excitation"] == "rich"
        }
        self.assertLess(b["paired_end_current", "hy"]["angle_rms_deg"], 0.04)
        self.assertGreater(b["literal_next_voltage", "hy"]["angle_rms_deg"], 80)
        self.assertGreater(
            b["literal_next_voltage", "hy"]["one_tick_later_label_angle_rms_deg"], 50
        )
        self.assertGreater(b["paired_double_RL", "hy"]["angle_rms_deg"], 16)
        self.assertLess(b["oracle_flux_increment", "hy"]["angle_rms_deg"], 1e-10)
        self.assertAlmostEqual(
            b["oracle_flux_increment", "hy"]["one_tick_later_label_angle_rms_deg"], 60
        )
        self.assertGreater(b["paired_end_current", "prior_derivative_average"]["angle_rms_deg"], 40)
        self.assertEqual(self.r["source_adrc_mul_reduction_percent"], 30)
        self.assertLess(self.r["source_adrc_unweighted_operation_reduction_percent"], 22)


if __name__ == "__main__":
    unittest.main()

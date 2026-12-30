import os
import unittest

from benchmarks import classic_wensing_force_tracking as m


class WensingSourceForceTrackingTests(unittest.TestCase):
    def test_wrong_source(self):
        with self.assertRaises(ValueError):
            m.run(__file__)

    @unittest.skipUnless(os.getenv("OEAL_WENSING_PDF"), "exact source absent")
    def test_actual_vector_displays(self):
        r = m.run(os.environ["OEAL_WENSING_PDF"])
        rows = r["rows"]
        self.assertEqual(len(rows), 6)
        self.assertEqual(sum(a["common_piecewise_segments"] for a in rows), 1748)
        self.assertEqual(sum(a["native_display_integrator_steps"] for a in rows), 2042)
        self.assertEqual(
            max(a["count_within_half_percentage_point"] for a in r["metric_comparisons"].values()),
            2,
        )
        self.assertAlmostEqual(
            rows[0]["pooled"]["abs_error_over_abs_measured_percent"], 29.14764, places=4
        )
        self.assertAlmostEqual(
            rows[-1]["pooled"]["abs_error_over_abs_measured_percent"], 22.763, places=3
        )
        self.assertLess(rows[1]["hops"][1]["visible_coverage"], 0.999)
        self.assertLess(max(a["independent_abs_integral_error_N_ms"] for a in rows), 1e-12)
        self.assertLess(
            max(a["native_display_squared_integral_max_error_N2_ms"] for a in rows), 1e-10
        )
        self.assertFalse(r["hardware_acceptance"])

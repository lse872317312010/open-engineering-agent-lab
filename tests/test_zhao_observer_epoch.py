"""Exact source transcription, encoder epochs and independent algebra controls."""
import math
import unittest

from benchmarks import zhao_observer_epoch as b


class TestZhaoObserverEpoch(unittest.TestCase):
    def test_encoder_epoch(self):
        r = b.run()
        self.assertEqual([round(x["stale_sample_bias_deg"], 8)
                          for x in r["fixed_speed_encoder"]], [1.8,3.,4.5])
        self.assertEqual([x["complete_intervals"] for x in r["ramps"]], [9000,13846])
        self.assertAlmostEqual(r["ramps"][1]["terminal_partial_interval_s"], .0000153846153846)
        for row in r["ramps"]:
            self.assertLess(row["wrapped_difference_error_rad"], 1e-12)
            self.assertGreater(row["bias_span_deg"], 2.699)
        self.assertAlmostEqual(r["steady_rms_conditional_bias_comparison"][2]
                               ["hypothetical_stale_rms_interval_deg"][0],1.895)
        self.assertFalse(r["actual_asmo_pll_verified"])
        self.assertFalse(r["native_physical_closed_loop"])

    def test_detector_and_gain(self):
        r = b.detector_cases()
        self.assertTrue(all(x["slope_true_angle"]<0 for x in r[:3]))
        self.assertTrue(r[3]["slope_true_angle"]>0 and not r[3]["source_speed_domain"])
        self.assertEqual(r[4]["slope_true_angle"],0)
        self.assertLess(max(x["native_park_reference_max"] for x in r),1e-14)
        self.assertLess(max(x["fd_slope_error"] for x in r),1e-9)
        g = b.gain_cases()
        self.assertEqual([x["frozen_algebra_iteration_contracts"] for x in g],
                         [True,True,False,False,False])
        self.assertLess(max(x["iteration_closed_form_max_error"] for x in g),1e-12)
        self.assertLess(g[-1]["stale_iteration10_gain"],0)
        self.assertLess(max(x["corrected_imaginary_residual"] for x in b.lag_cases()),1e-15)
        self.assertTrue(all(x["compensated_amplitude_ratio"]<1 for x in b.lag_cases()))

    def test_negative_inputs(self):
        for args in ((600,0.,0.),(600,math.nan,.1)):
            with self.assertRaises(ValueError):
                b.angle_increment(*args)
        with self.assertRaises(ValueError):
            b.normalized_gain(-1,.4,0.)
        with self.assertRaises(ValueError):
            b.phase_detector(600,math.inf,0.)
        self.assertEqual(b.wrap(-math.pi),math.pi)
        self.assertEqual(b.canonical(b.run()), b.canonical(b.run()))

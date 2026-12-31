import unittest

from benchmarks.frikha_modal_ports import crossover_inductance, run


class FrikhaModalPortsTest(unittest.TestCase):
    def test_discrimination(self):
        r = run()
        b = r["bounds"]
        self.assertFalse(b["printed_PM_overlaps_exact_half_sample"])
        self.assertLess(b["exact_exponential_PM_outer_deg"][1],72.485)
        self.assertAlmostEqual(b["nominal_xy_crossover_L_H"],9.211438108e-6,14)
        for p in r["ports"]:
            self.assertEqual(p["line_voltage_rank"],4)
            self.assertEqual(p["line_null_witness"],0)
            self.assertEqual(p["two_common_mode_null_error"],0)
            self.assertLess(p["balanced_power_metric_error"],1e-14)
            self.assertLess(p["dqxy_null_witness"],1e-15)
            self.assertLess(p["P_normalized_gram_error"],1e-15)
            self.assertLess(p["co_rotating_derivative_error"],1e-10)
            self.assertGreater(p["literal_xy_counter_rotation_error"],.5)
            self.assertLess(p["reflected_xy_counter_rotation_error"],1e-10)
            self.assertGreater(min(p["full_positive_min_eigen_H"]),0)
            self.assertLess(p["same_dq_block_error_H"],1e-18)
            self.assertGreater(p["phase_inductance_difference_H"],1e-8)
        for resp in r["unit_hold_responses"]:
            self.assertLess(resp["rk4_parity_A_per_V"],1e-9)
        self.assertGreater(r["unit_hold_responses"][0]["unit_voltage_sensitivity_A_per_V"][0],
                           r["unit_hold_responses"][2]["unit_voltage_sensitivity_A_per_V"][0])

    def test_negative(self):
        for args in ((0,36,869.82),(.05,36,float("inf")),(1e-8,1e-8,869.82)):
            with self.assertRaises(ValueError):
                crossover_inductance(*args)


if __name__ == "__main__":
    unittest.main()

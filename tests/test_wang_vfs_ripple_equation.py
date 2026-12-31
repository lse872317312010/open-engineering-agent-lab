import unittest
from unittest.mock import patch

from benchmarks.wang_vfs_ripple_equation import check_duty, run


class RippleEquation(unittest.TestCase):
    def test_scoped(self):
        r=run()
        self.assertEqual(len(r["conditions"]),4)
        self.assertEqual(r["matched_m_angle_count"],24)
        self.assertEqual(r["Eq21_printed_A3_A4"],"unbound; literal maximum not evaluated")
        self.assertLess(r["paired_initial_rotor_difference_reference_error_A"],1e-12)
        self.assertLess(r["paired_alternate_native_error_A"],1e-8)
        for c in r["conditions"]:
            self.assertEqual(len(c["rows"]),36)
            rows=[x for x in c["rows"] if x["admitted"]]
            self.assertTrue(rows)
            self.assertTrue(any(not x["admitted"] for x in c["rows"]))
            for x in rows:
                self.assertLess(x["max_native_complex_pair_error_A"],1e-8)
                self.assertLess(x["equal_mean_voltage_error_V"],1e-10)
                self.assertLess(x["maximum_R_omission_bound_violation_A"],1e-10)
                self.assertGreater(x["maximum_R_omission_A"],0)
            for key in ("Eq19_peak_A","finite_R_peak_A"):
                v=[x[key] for x in c["sectors"]]
                self.assertGreater(min(v[1],v[4]),max(v[0],v[2],v[3],v[5]))

    def test_pin_failure_before_native(self):
        with patch("benchmarks.wang_vfs_ripple_equation.PINS", {
            "benchmarks/wang_pwm_split.py": "0"*64
        }), patch("benchmarks.wang_vfs_ripple_equation.comparison") as native:
            with self.assertRaises(ValueError):
                run()
            native.assert_not_called()

    def test_domain(self):
        for d in ((0,.3,.6),(.2,.2,.8),(.2,.3,1.)):
            with self.assertRaises(ValueError):
                check_duty(d)


if __name__ == "__main__":
    unittest.main()

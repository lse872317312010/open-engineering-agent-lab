"""Independent checks for the normalized two-mass study and its negative results."""

import unittest
from importlib.util import find_spec

import numpy as np

from benchmarks.track_e import kahsay


class KahsayAlgebra(unittest.TestCase):
    def test_pole_placement_and_observer(self):
        for t2 in (0.285, 0.570, 0.855):
            kp, ki, k1, k4 = kahsay.pole_gains(t2)
            tm, tc = 0.203, 0.0026
            polynomial = [
                1, (kp + k4 / tc) / tm, ki / tm + ((1 + k1) / tm + 1 / t2) / tc,
                kp / (tm*t2*tc), ki / (tm*t2*tc),
            ]
            np.testing.assert_allclose(polynomial, [1, 120, 5400, 108000, 810000], rtol=1e-10)
        q1, q2, q3 = kahsay.corrections()
        np.testing.assert_allclose(
            [q1, q2, q3], [54.81, -4932.9, -147987.0], rtol=1e-12,
        )

    def test_observer_equilibrium(self):
        estimates = (0.5, 0.65, 0.0)
        correct = kahsay.observer(0.5, 0.65, estimates)
        printed = kahsay.observer(0.5, 0.65, estimates, printed=True)
        np.testing.assert_array_equal(correct, [0, 0, 0])
        np.testing.assert_allclose(printed, [-0.65 / 0.203, 0.65, 0])


@unittest.skipUnless(find_spec("scipy"), "independent reference needs benchmarks/p6-requirements")
class KahsaySimulation(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.result = kahsay.probe()

    def test_event_grid_and_feedback(self):
        self.assertEqual(len(self.result["runs"]), 15)
        for name, run in self.result["runs"].items():
            trace = run["trace"]
            self.assertEqual(trace["sample_semantics"], "solver_samples")
            data = dict(zip(trace["columns"], np.array(trace["samples"]).T, strict=True))
            self.assertEqual(set(data), set(run["owners"]))
            np.testing.assert_allclose(data["time_s"], np.arange(6001) / 2000, atol=1e-15)
            load = np.r_[np.zeros(3000), np.full(3001, .65)]
            np.testing.assert_array_equal(data["load_nm"], load)
            self.assertEqual("est_speed_rad_s" in data, name.startswith("companion_dob"))
            self.assertLess(max(run["expm_abs_errors"].values()), 1e-5)
            kp, ki, k1, k4 = run["gains"]
            if name.startswith("f5_"):
                self.assertEqual([kp, ki, k1, k4], [22.0623, 124.0488, -0.0380, -0.0019])
            elif name.startswith("f9_"):
                self.assertEqual([kp, ki, k1, k4], [21.2853, 121.84, -0.0394, -0.0023])
            elif not name.startswith("companion_pole"):
                self.assertEqual([kp, ki, k1, k4], [21.9292, 121.84, -0.0481, -0.0010])
            np.testing.assert_allclose(
                data["motor_torque_nm"],
                kp * (.5 - data["motor_speed_rad_s"]) + data["integral_nm"]
                - k1 * data.get("est_shaft_nm", data["shaft_nm"]) - data["rate_term_nm"],
                atol=1e-12,
            )
            np.testing.assert_allclose(
                data["shaft_nm"], (data["motor_rad"] - data["load_rad"]) / .0026, atol=1e-12,
            )
            self.assertAlmostEqual(data["load_speed_rad_s"][-1], .5, delta=5e-6)

    def test_discrepancies_preserved(self):
        checks = self.result["checks"]
        self.assertGreater(checks["reversed_load_speed_delta_pu"], .05)
        self.assertLess(checks["halving_ratio"], .15)
        direct = self.result["runs"]["f7_exact_1x"]
        self.assertAlmostEqual(direct["start_peak_pu"], 10.9646)
        self.assertAlmostEqual(direct["load_min_pu"], .4347208444202208, delta=1e-6)
        self.assertFalse(direct["figure_checks"]["start_peak_pu"]["inside"])
        self.assertTrue(direct["figure_checks"]["load_min_pu"]["inside"])
        self.assertGreater(checks["eq25"][0]["conditional_mae"][0], .0034)

    def test_feedback_sources_and_held_out_extrema(self):
        for name, run in self.result["runs"].items():
            if name.startswith("companion_dob"):
                self.assertNotIn("load_speed_rad_s", run["targets"])
                self.assertNotIn("shaft_nm", run["targets"])
                self.assertEqual(run["targets"]["est_shaft_nm"], ["pi"])
                self.assertEqual(run["targets"]["rate_term_nm"], ["pi"])
                self.assertEqual(run["owners"]["rate_term_nm"], "dob")
            else:
                self.assertNotIn("est_shaft_nm", run["targets"])
                self.assertEqual(run["targets"]["shaft_nm"], ["pi"])
            if not name.startswith(("f7_", "companion_dob")):
                self.assertEqual(run["figure_checks"], {})
            else:
                self.assertEqual(len(run["figure_checks"]), 6)
                for key, reading in run["figure_checks"].items():
                    self.assertEqual(reading["inside"], not key.startswith("start_"))

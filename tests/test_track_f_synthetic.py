"""Reproducible tests for scoped synthetic Track F witnesses."""

import importlib.util
import sys
import unittest
from pathlib import Path

import numpy as np

path = Path(__file__).resolve().parents[1] / "benchmarks" / "track_f_synthetic.py"
spec = importlib.util.spec_from_file_location("track_f_synthetic", path)
m = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = m
spec.loader.exec_module(m)


@unittest.skipUnless(importlib.util.find_spec("scipy") is not None, "optional scipy unavailable")
class TrackF(unittest.TestCase):
    def test_thermal_agreement(self):
        d = m.thermal_probe()
        self.assertLess(max(d["operator_degC"], d["native_rate_K_s"], d["detuning_K"]), 1e-9)
        self.assertGreater(d["euler_zoh_gap_K"], 0.01)

    def test_thermal_negative_loss(self):
        with self.assertRaises(ValueError):
            m.thermal_euler(
                np.zeros(4), np.zeros(2), np.zeros((4, 6)), np.ones(4), -np.ones(4), 0.5,
            )

    def test_thermal_singular_capacity(self):
        with self.assertRaises(ValueError):
            m.thermal_euler(
                np.zeros(4), np.zeros(2), np.zeros((4, 6)), np.zeros(4), np.ones(4), 0.5,
            )

    def test_mechanical_native(self):
        d, _ = m.mechanical_probe()
        self.assertLess(d["forecast_native_rk4_max_error"], 2e-7)
        self.assertLess(d["max_actual_shaft_pu"], 0.6)
        self.assertTrue(d["stale_changes_estimated_load"])
        self.assertGreater(d["load_mae_stale_epoch"], d["load_mae_same_epoch"])

    def test_infeasible_not_silent(self):
        self.assertIsNone(m.select_move(np.array([2.0, 2.0, 2.0, 0.0]), 0.2))

    def test_mtpa_radius_and_torque(self):
        for r in (1, 10, 20):
            d, q = m.mtpa(r)
            self.assertAlmostEqual(np.hypot(d, q), r, places=11)
            self.assertGreaterEqual(m.torque(d, q), m.torque(0, r))

    def test_mtpa_voltage_is_independent_constraint(self):
        x, q = m.mtpa(20)
        self.assertLess(np.hypot(*m.required_voltage(x, q, 50)), 48 / np.sqrt(3))
        self.assertGreater(np.hypot(*m.required_voltage(x, q, 900)), 48 / np.sqrt(3))

    def test_mtpa_outside_fit(self):
        with self.assertRaises(ValueError):
            m.mtpa(21)

    def test_static_native_rates(self):
        d, _ = m.magnetic_probe()
        self.assertLess(d["grid_gap_Nm"], 1e-6)
        self.assertLess(d["native_steady_current_rate_A_s"], 1e-9)
        self.assertEqual(d["statically_infeasible_points"], 40)


if __name__ == "__main__":
    unittest.main(verbosity=2)

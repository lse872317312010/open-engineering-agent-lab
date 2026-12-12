"""Analytic limits for work direction, angular units and cubic bounds."""

import math
import unittest

import numpy as np
from compare_work import angle_grid, budgets, compare, derivative
from scipy.interpolate import CubicSpline


class WorkChecks(unittest.TestCase):
    def test_constant_torque_both_signs_and_seam(self):
        for direction in (-1, 1):
            x = angle_grid(359.25, direction, 20)
            self.assertTrue(np.all(np.diff(x) > 0))
            self.assertAlmostEqual(x[-1], 15)
            self.assertEqual(np.count_nonzero(np.isclose((359.25 + direction * x) % 1, 0)), 15)
            table = CubicSpline(np.arange(91), np.full((91, 3, 3), 1.0), bc_type="periodic")
            a, b = budgets(table, x, 359.25, direction, 0.2, 0.03, 0.88, 0.95)
            target = 0.03 + np.deg2rad(x) * direction * 0.8
            np.testing.assert_allclose(a, target, atol=1e-12)
            np.testing.assert_allclose(b, target, atol=1e-12)

    def test_energy_derivative_in_radians(self):
        x = np.deg2rad(np.arange(31) / 2)
        energy = 4.1 + x**4 - 0.3 * x
        np.testing.assert_allclose(derivative(energy), (0.3 - 4 * x**3)[2:-2], atol=1e-10)

    def test_report_rejects_changed_bound(self):
        with self.assertRaises(AssertionError):
            compare({"levels": [{"min_upper_j": -0.037}]}, {"levels": [{"min_upper_j": 0.037}]})

    def test_cubic_response_is_bounded(self):
        values = np.random.default_rng(911).normal(size=(91, 3, 3))
        values[-1] = values[0]
        table = CubicSpline(np.arange(91), values, bc_type="periodic")
        for direction in (-1, 1):
            x = angle_grid(1.3, direction, 20)
            ref, upper = budgets(table, x, 1.3, direction, 0.0, 0.0, 0.88, 0.95)
            self.assertTrue(np.all(upper >= ref - 1e-12))
            for ratio in (0.0, 0.25, 0.5, 0.75, 1.0):
                angle = 1.3 + direction * (x[:-1] + ratio * np.diff(x))
                torque = direction * table(angle)
                cap = 2 * 0.95 / math.sqrt(3) / 1.5
                bound = np.diff(upper) / np.deg2rad(np.diff(x))
                for y in (0, 2):
                    test = (1 - cap) * torque[:, :, 1] + cap * torque[:, :, y]
                    self.assertTrue(np.all(bound[:, None] >= test - 1e-11))


if __name__ == "__main__":
    unittest.main()

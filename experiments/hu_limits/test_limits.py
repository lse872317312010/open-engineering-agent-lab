"""Analytic tests frozen before implementing the new envelope and controller."""

import math
import unittest

import numpy as np
from envelope import bus_integral, phase_q, torque_ceiling


class Limits(unittest.TestCase):
    def test_clamp_and_launch(self):
        t = np.array([0, 1e-6, 1e-3])
        slope = 0.95 / 80e-6
        knee = (13.9 - 10.8) / slope
        expected = [0, 10.8e-6 + slope * 0.5e-12, 13.9e-3 - 0.5 * slope * knee**2]
        np.testing.assert_allclose(bus_integral(t), expected, atol=1e-15)

    def test_phase_support(self):
        phi = np.array([0, np.pi / 6])
        for sign in (-1, 1):
            q = phase_q(phi, np.zeros(2), sign, np.array([0.0, 0.0]))
            np.testing.assert_allclose(q[:, 0], [2 * 0.95 / math.sqrt(3), 0.95], atol=2e-12)

    def test_constant_and_linear_torque(self):
        coeff = np.zeros((2, 4, 3, 3))
        cap = np.array([[0.5, 0.2], [0.4, 0.7]])
        d = np.array([-0.6, 0.0, 0.6])
        for sign in (-1, 1):
            flat = torque_ceiling(coeff + 0.6, d, cap, sign)
            np.testing.assert_allclose(flat, sign * 0.6, atol=1e-12)
            slope = coeff + np.array([-1.5, 0.0, 1.5]) * 0.39
            np.testing.assert_allclose(
                torque_ceiling(slope, d, cap, sign), np.array([0.5, 0.7]) * 0.39, atol=1e-12
            )

    def test_wrong_sign_must_fail(self):
        with self.assertRaises(ValueError):
            torque_ceiling(
                np.zeros((1, 4, 3, 3)) + np.array([0.1, 0.0, -0.1]),
                np.array([-0.6, 0.0, 0.6]),
                np.ones((1, 2)),
                1,
            )


if __name__ == "__main__":
    unittest.main()

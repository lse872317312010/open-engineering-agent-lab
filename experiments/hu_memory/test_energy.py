"""Analytic and adversarial checks independent of the registered trajectories."""

import math
import unittest

import numpy as np
from frozen import CFG, b
from joules import H, R, ledger


class Energy(unittest.TestCase):
    def test_analytic_decay_and_constant(self):
        for scale in [0.4, 1, 1.3]:
            inductance = CFG["nominal_inductance_h"] * scale
            i = np.array([0.1j, 1.2 + 2j])
            end = i * math.exp(-R * H / inductance)
            _, hi, mag, res = ledger(0, scale, i, end, np.zeros_like(i))
            np.testing.assert_allclose(
                hi[1], 0.75 * inductance * (abs(i) ** 2 - abs(end) ** 2), atol=1e-17, rtol=0
            )
            np.testing.assert_allclose(res, 0, atol=1e-17)
            _, hi, mag, res = ledger(0, scale, i, i, i * R)
            np.testing.assert_allclose(hi[1], 1.5 * H * R * abs(i) ** 2, atol=1e-17, rtol=0)
            np.testing.assert_allclose(hi[0], hi[1], atol=1e-17)
            np.testing.assert_array_equal(hi[2], np.zeros_like(hi[2]))

    def test_sign_and_negative_controls(self):
        hz = 615
        g, a, d = b.independent().plant(CFG, hz, 0.65)
        i = np.array([0.5 - 4j, -0.1 + 2j])
        v = np.array([3 - 6j, 8j])
        end = g * i + a * v + d
        x = ledger(hz, 0.65, i, end, v)
        y = ledger(-hz, 0.65, i.conjugate(), end.conjugate(), v.conjugate())
        self.assertLess(x[1][2, 0], 0.0)
        self.assertGreater(x[1][2, 1], 0.0)
        for left, right in zip(x, y, strict=True):
            np.testing.assert_allclose(left, right, atol=1e-16, rtol=0)
        for current, volts in [(end + 0.1, v), (end, -v), (end, np.array([1, np.nan]))]:
            with self.assertRaises(ValueError):
                ledger(hz, 0.65, i, current, volts)

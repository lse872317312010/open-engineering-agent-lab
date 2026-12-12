"""Independent reference limits, registered before the segmented plant experiment."""

import math
import unittest

import numpy as np
from design import aggregate, inertia, offsets, score_windows


class DesignTests(unittest.TestCase):
    def test_uniform_disk(self):
        self.assertAlmostEqual(inertia(0.0), 0.002)
        self.assertAlmostEqual(inertia(1.2), 0.008)
        for invalid in [-1, math.inf, math.nan]:
            with self.assertRaises(ValueError):
                inertia(invalid)

    def test_equal_packets_and_wave_orders(self):
        for n in (1, 2, 3, 5):
            a = np.radians(offsets(n))
            self.assertAlmostEqual(sum(a), 0.0)
            for order in range(1, 7):
                factor = np.exp(24j * order * a).mean()
                self.assertAlmostEqual(abs(factor), float(order % n == 0), places=12)
            self.assertAlmostEqual(
                np.mean(np.cos(4 * a)), math.sin(math.pi / 6) / (n * math.sin(math.pi / (6 * n)))
            )

    def test_same_stationary_current(self):
        def analytic(theta, dq):
            # Ideal isotropic inductance, magnet flux along each local d axis.
            return 0.05 + 0.001 * dq, 0.3 * dq.imag + np.sin(24 * theta)

        current = np.array([0.1 + 0.4j, -0.1 - 0.4j])
        theta = np.array([0.2, -0.4])
        flux, torque = aggregate(analytic, theta, current, offsets(3))
        factor = (1 + 2 * math.cos(math.radians(20))) / 3
        np.testing.assert_allclose(flux, 0.05 * factor + 0.001 * current, atol=1e-13)
        np.testing.assert_allclose(torque, 0.3 * factor * current.imag, atol=1e-13)

    def test_rolling_not_final(self):
        e = np.zeros(420)
        e[110:310] = 0.15
        peak, rms, start = score_windows(e)
        self.assertEqual(peak, 0.15)
        self.assertAlmostEqual(rms, 0.15)
        self.assertEqual(start, 110)
        with self.assertRaises(ValueError):
            score_windows(e[:199])


if __name__ == "__main__":
    unittest.main()

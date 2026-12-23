"""Oracles for the boundary representation and the direction of stress."""

import math
import unittest
from pathlib import Path

import numpy as np
from annulus import LENGTH_M, LIMITS, MU0, published, torques
from extract_rings import COUNT, RADII_M, circle, extract

THETA = np.arange(COUNT) * (math.tau / COUNT)
W = math.log(RADII_M[1] / RADII_M[0])


class Fourier(unittest.TestCase):
    def test_sign_scale_and_common_rotation(self):
        for k in (1, 64, 65, 129, 130, 257):
            value = math.pi * LENGTH_M / MU0 * k * k * 2e-8 / math.sinh(k * W)
            for phase in (0, 1.37):
                x = np.array([1e-4 * np.cos(k * THETA - phase), 2e-4 * np.sin(k * THETA - phase)])
                expected = {str(n): value if n >= k else 0.0 for n in LIMITS}
                t, s = torques(x, 0.0)
                for key, v in expected.items():
                    self.assertAlmostEqual(t[key], v, delta=1e-10)
                self.assertAlmostEqual(s, value, delta=1e-10)
                self.assertAlmostEqual(torques(x, math.pi / k)[1], -value, delta=1e-10)
                self.assertAlmostEqual(torques(x, math.pi / 2 / k)[1], 0, delta=1e-10)

    def test_constant_and_gauge(self):
        a = np.array([0.001 * np.cos(4 * THETA), 0.0002 * np.sin(4 * THETA)])
        self.assertAlmostEqual(torques(a, 0.7)[1], torques(a + 0.031, 0.7)[1], delta=1e-12)
        values, stress = torques(np.ones((2, COUNT)), 0)
        self.assertEqual(set(values.values()), {0.0})
        self.assertEqual(stress, 0.0)

    def test_nyquist_convention(self):
        k = COUNT // 2
        amplitude = 1e-4
        a = amplitude * (-1.0) ** np.arange(COUNT)
        got, stress = torques(np.array([a, a]), math.pi / (2 * k))
        value = -math.pi * LENGTH_M / MU0 * k**2 * amplitude**2 / math.sinh(k * W)
        self.assertAlmostEqual(got["258"], value, delta=1e-10)
        self.assertAlmostEqual(stress, 0, delta=1e-12)

    def test_invalid(self):
        for x in (np.ones((COUNT, 2)), np.full((2, COUNT), np.nan)):
            with self.assertRaises(ValueError):
                torques(x, 0)

    def test_ring_coordinates(self):
        radius = RADII_M[0]
        rows = [
            f"{radius * math.cos(t)} {radius * math.sin(t)} {i} -1".encode()
            for i, t in enumerate(THETA)
        ]
        seq = list(range(COUNT))
        samples = circle(rows, seq[47:] + seq[:47], radius)
        np.testing.assert_array_equal(np.frombuffer(samples, dtype="<f8"), np.arange(COUNT))
        for wrong in (seq[:-1], seq[:-1] + [0], seq[:-1] + [-1]):
            with self.assertRaises(ValueError):
                circle(rows, wrong, radius)
        with self.assertRaises(ValueError):
            circle(rows, seq, 100 * radius)
        rows[0] = rows[1]
        with self.assertRaises(ValueError):
            circle(rows, seq, radius)

    def test_truncated_solution(self):
        with self.assertRaises(ValueError):
            extract(b"problem", b"solution", 0)


@unittest.skipUnless((Path(__file__).resolve().parent / "rings").is_dir(), "local ring exercise")
class Archived(unittest.TestCase):
    def test_raw_recompute(self):
        info = published()
        self.assertEqual(info["angles"], 181)
        self.assertLessEqual(info["stress_vs_sum"]["peak_abs_nm"], 1e-10)
        self.assertEqual(set(info["cutoffs"]), set(map(str, LIMITS)))

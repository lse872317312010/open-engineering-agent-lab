"""Analytic fixtures fixed before numerical implementation."""

import unittest

import numpy as np
from poles import classification, determinant, jury, real_determinant, upper_gain
from schedule import product_by_runs, product_by_steps, stationary_hold


class Roots(unittest.TestCase):
    def test_double_root_and_hidden_mode(self):
        # A=1, B=1/2, c=2, d=-1/2, e=3/2. Independent pencil.
        # K=1/4 gives the quadratic (z-1/4)^2.
        for p in (0.5, 1, 1.125, 0.25 - 0.5j):
            F = np.array(
                [
                    [p - 0.5, 1.5, -p / 2, 0.5],
                    [-0.25, 1, -p / 4, 0],
                    [-1, 0, 0, 0],
                    [-0.375, 1.5, -0.375 * p, 0],
                ]
            )
            for z in [0, 0.25, 1, 1j, -1 + 0.5j]:
                d = determinant(z, p, p, 0.25, 2, 0.25)
                self.assertAlmostEqual(d, z * (z - p) * (z - 0.25) ** 2)
                self.assertAlmostEqual(d, np.linalg.det(z * np.eye(4) - F))
        self.assertEqual(classification(1.125), "outside")
        self.assertEqual(classification(1), "boundary")
        self.assertEqual(classification(0.5), "inside")
        self.assertGreater(min(jury(0.5625, 8 / 9)), 0)  # quadratic alone passes

    def test_general_mismatch_and_coefficient_conjugation(self):
        z, p, q = 0.21 - 0.37j, 0.3j, 0.4
        F = np.array(
            [
                [p - 0.5, 1.5, -q / 2, 0.5],
                [-0.25, 1, -q / 4, 0],
                [-1, 0, 0, 0],
                [-0.375, 1.5, -0.375 * q, 0],
            ]
        )
        pencil = z * np.eye(4) - F
        expected = np.linalg.det(pencil) * np.linalg.det(z * np.eye(4) - F.conjugate())
        got = real_determinant(z, p, q, 0.25, 2, 0.25)
        self.assertAlmostEqual(expected, got)
        self.assertGreater(abs(got - abs(np.linalg.det(pencil)) ** 2), 1e-4)
        self.assertGreater(abs(got - real_determinant(z, p, p, 0.25, 2, 0.25)), 1e-4)

    def test_distinct_jury_faces(self):
        self.assertEqual(jury(0, 0.5)[0], 0)
        self.assertAlmostEqual(upper_gain(0.5), 2)
        self.assertAlmostEqual(upper_gain(1.25), 4 / 3)
        self.assertAlmostEqual(upper_gain(0.25), 4 / 3)
        for a in (0.0, 0.5, 0.75, 1, 1.25, 5):
            edge = upper_gain(a)
            self.assertGreater(min(jury(0.9999 * edge, a)), 0)
            self.assertAlmostEqual(min(jury(edge, a)), 0)
            self.assertLess(min(jury(1.0001 * edge, a)), 0)

    def test_dc_blind_to_dropped_queue(self):
        h, j = 2 + 3j, -1 + 4j
        c, d, e = 2 * h.conjugate(), (j - h).conjugate(), (h + j).conjugate()
        self.assertEqual(h * (c + d) + j * e, 50)
        self.assertEqual(h * c, 26)
        self.assertEqual(h * c + j * e, 53 + 11j)
        self.assertEqual(h * d + j * e, 24)


class Schedule(unittest.TestCase):
    def test_rotating_hold(self):
        self.assertAlmostEqual(stationary_hold(2 + 3j, 10000, 25e-6), 3 - 2j)
        self.assertAlmostEqual(stationary_hold(2 + 3j, -10000, 25e-6), -3 + 2j)

    def test_causal_product_and_prefixes(self):
        # Noncommuting matrices. Tick zero uses the current sample.
        initial = np.diag([2.0, 1.0])
        on = np.array([[0, 1.0], [1.0, 0]])
        late = np.array([[2.0, 0], [0, 0.5]])
        expected = [2, 4, 8, 8, 4, 4]
        for func in (product_by_steps, product_by_runs):
            logs = func(initial, on, late, np.array([0, 1, 1, 0, 1, 0]), [1, 2, 3, 4, 5, 6])
            np.testing.assert_allclose(logs, np.log10(expected), atol=2e-14)

    def test_very_long_growth_and_decay(self):
        for scale in (0.1, 10.0):
            a = np.eye(2) * scale
            for func in (product_by_steps, product_by_runs):
                logs = func(a, a, a, np.zeros(4096, dtype=bool), [1, 320, 4096])
                np.testing.assert_allclose(
                    logs, np.log10(scale) * np.array([1, 320, 4096]), atol=1e-9
                )


if __name__ == "__main__":
    unittest.main()

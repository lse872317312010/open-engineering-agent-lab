"""Analytic limits fixed before the numerical implementation."""

import unittest

import numpy as np
from design import b
from spectral import blocks, certified, coefficients, crosscheck, jacobian, kernel, numerical


class Limits(unittest.TestCase):
    def test_exact(self):
        for age in (0, 12500, 25000):
            row = coefficients(1, age)
            self.assertEqual(row["x"], 1)
            self.assertAlmostEqual(row["y"], 1)
            self.assertAlmostEqual(row["det"], 0)
            self.assertAlmostEqual(row["trace"], 0)
            self.assertTrue(certified(1, age)["inside"])

    def test_fresh(self):
        for s in (0.4, 0.5, 0.83, 1, 1.8):
            row = coefficients(s, 0)
            n, a, x = (row[k] for k in ("n", "a", "x"))
            self.assertAlmostEqual(row["det"], 0)
            self.assertAlmostEqual(row["trace"], (1 - x) * (a + n - a * n))
            self.assertEqual(certified(s, 0)["inside"], s >= 0.5)

    def test_last(self):
        for s in (0.4, 0.5, 1, 1.4):
            row = coefficients(s, 25000)
            self.assertAlmostEqual(row["n"], row["d"])
            self.assertAlmostEqual(row["y"], 1)

    def test_interval(self):
        rows = numerical()
        a, b0, c, d, e = rows["ages"]
        self.assertEqual((b0 - a, e - d), (1, 1))
        self.assertEqual(c, (b0 + d) // 2)
        self.assertEqual(
            [row["inside"] for row in rows["boundary"]], [False, True, True, True, False]
        )
        for s in (0.5, 0.6, 1.04, 1.3):
            for tau in rows["ages"]:
                self.assertTrue(certified(s, tau)["inside"])

    def test_unphysical(self):
        for s, age in ((0, 0), (-2, 0), (1, -1), (1, 25001), (1, 0.5)):
            with self.assertRaises(ValueError):
                certified(s, age)

    def test_phase(self):
        src = b.sources()
        v = b.independent()
        for hz in (-3500 / 3, 125):
            for tau in (0, 7750, 25000):
                A = blocks(v, hz, 0.65, tau)
                B = blocks(v, -hz, 0.65, tau)
                np.testing.assert_allclose(A, B.conj(), atol=1e-12)
                J = jacobian(src, hz, 0.65, tau)
                self.assertLess(float(np.max(abs(v.real_blocks(A) - J))), 2e-7)
                crosscheck(hz, 0.65, tau, A, J, v)
                with self.assertRaises(ValueError):
                    crosscheck(hz, 0.65, tau, B, J, v)
                with self.assertRaises(ValueError):
                    crosscheck(hz, 0.65, tau, A, J + 0.001, v)

    def test_proof_inventory(self):
        self.assertEqual(len(kernel()), 12)

"""Finite diagnostic contracts. Independent of the long CLI evidence runs."""

import math
import unittest
from importlib.util import find_spec

import numpy as np

from benchmarks import he_three_point as h

SCIPY = find_spec("scipy") is not None


class Flux(unittest.TestCase):
    def test_held_words(self):
        # Full- and half-cycle Gauss integration with voltage uncertainty and either physical sign.
        z, d = np.polynomial.legendre.leggauss(16)
        t = (1 + z) * h.H / 2
        x = np.array([0.2 - 0.7j, -1 + 2j, 1 - 4j, 0.83 + 2.33j])
        u = np.array([23 - 120j, -15 + 82j, 14 + 30j, -125 + 30j])
        noise = 0.008 * np.array([1 + 1j, 1 - 1j, -1 + 1j, -1 - 1j])
        for r, ell in ((0.5, 0.004), (0.9, 0.0075), (0.9, 0.004), (0.5, 0.0075)):
            for w in (-815.0, 0.0, 556.0):
                e = np.exp(-1j * w * h.H)
                a = np.exp(-r / ell * h.H)
                k = h.H / 2 * d @ np.exp(-r * t / ell) / ell
                f = h.H / 2 * d @ np.exp((-r / ell - 1j * w) * t) / ell
                for psi in (-0.13, 0.13):
                    b = -1j * w * psi * f
                    mid = e * a * x + k * e * u + b
                    end = e * a * mid + k * e**2 * u + b
                    adc = np.column_stack((x + noise, mid - noise, end + np.roll(noise, 1)))
                    lo, hi = h.three(w, adc, math.sqrt(2) * 0.008)
                    needed = h.required_axis_a(w, adc, r, ell, psi)
                    self.assertLessEqual(max(needed), 0.008 + 1e-12)
                    truth = ((1 - e) * b).real
                    self.assertTrue(np.all(lo < truth) and np.all(hi > truth))
                    lq, hq = h.ends(w, adc[:, 0], adc[:, 2], u + 1j, 0.008, 1.0)
                    self.assertTrue(np.all(lq <= (b * (1 + a * e)).imag + 1e-12))
                    self.assertTrue(np.all(hq >= (b * (1 + a * e)).imag - 1e-12))
                    if not w:
                        self.assertTrue(np.all(lo < 0) and np.all(hi > 0))

    def test_required_error_is_attained(self):
        for w in (0.0, -550.0, 650.0):
            e = np.exp(-1j * w * h.H)
            a = np.exp(-0.64 / 0.0055 * h.H)
            g = np.array([a * e**2, -(1 + a) * e, 1.0])
            # Saturate a support plane of the complex error polygon.
            err = 0.012 * (np.sign(g.real) - 1j * np.sign(g.imag))
            eps = h.required_axis_a(w, err[None, :], 0.64, 0.0055, 0.0)
            self.assertAlmostEqual(eps[0], 0.012)
        with self.assertRaises(ValueError):
            h.required_axis_a(w, np.zeros((1, 3)), 0.64, 0.0, -0.142)

    def test_shared_clock(self):
        t = np.arange(7) * h.H
        y = np.exp(102j * t)
        z = h.sampled(t, y)
        np.testing.assert_array_equal(z[:-1, -1], z[1:, 0])
        for epoch in (t[:-1], t[[0, 1, 1, 3, 4, 5, 6]], t + np.eye(7)[4] * 1e-8, 2 * t):
            with self.assertRaises(ValueError):
                h.sampled(epoch, y[: len(epoch)])
        with self.assertRaises(ValueError):
            h.ends(100.0, y, y, y, np.ones((7, 1)), 0.0)
        with self.assertRaises(ValueError):
            h.ends(math.pi / (4 * h.H), y, y, y, 0.0, 0.0)

    def test_impossible_clock_or_half(self):
        x = np.zeros((2, 3))
        for bad in (-1.0, float("nan"), float("inf")):
            with self.assertRaises(ValueError):
                h.three(25, x, bad)
        with self.assertRaises(ValueError):
            h.three(1.2 / h.H, x, 0.0)
        with self.assertRaises(ValueError):
            h.three(25, x, 0.0, dwell_s=np.ones((2, 2, 1)), word_v=np.zeros((2, 2, 1)))
        with self.assertRaises(ValueError):
            h.three(25, x, 0.0, word_v=np.zeros((2, 2, 1)))
        with self.assertRaises(ValueError):
            h.three(25, x, 0.0, delta_v=1.0)
        self.assertGreater(h.common([1.0, -2.0], [3.0, -1.0])["gap_a"], 0)
        self.assertEqual(h.common([1.0, -2.0], [3.0, 1.0])["gap_a"], 0)


if SCIPY:
    from benchmarks import cd4_choi as c


@unittest.skipUnless(SCIPY, "offline matrix flow uses SciPy")
class Observer(unittest.TestCase):
    def test_zero_regressor_and_bad_input(self):
        # At rest W is entirely hidden. Identical port logs never identify the tap.
        q = np.zeros((4, 2))
        limits, bits = c.infer(q, q, 0.0, q, q, 0.0)
        self.assertTrue(bits.all())
        self.assertIsNone(limits["max_W_rad_s"])
        u = q.copy()
        u[2, 0] = 1
        self.assertFalse(c.infer(q, q, 0.0, u, q, 0.0)[1][-1])
        with self.assertRaises(ValueError):
            c.infer(q, q, 0.0, q, q, -1.0)
        with self.assertRaises(ValueError):
            c.infer(q, q, 0.0, q[:-1], q, 0.0)


class Carrier(unittest.TestCase):
    def test_wrap_and_voltage(self):
        from benchmarks import cd4_wang as v

        def pair(first, last):
            def part(gap, j):
                out = [
                    (gap, (0, 0, 0)),
                    (100, (1, 0, 0)),
                    (311, (1, 1 - j, j)),
                    (v.N - gap - 411, (1, 0, 0)),
                ]
                return out if not j else out[::-1]

            return [part(first, 0), part(last, 1)]

        s, t = pair(6, 2), pair(2, 6)
        self.assertTrue(v.audit(s)["timing_ok"])
        self.assertTrue(v.audit(t)["timing_ok"])
        self.assertFalse(v.audit(s + t)["timing_ok"])
        self.assertEqual(v.audit(s + t)["low_ticks"][0], [4, 12])
        self.assertTrue(v.audit(pair(3, 4))["timing_ok"])
        self.assertFalse(v.audit(pair(3, 3))["timing_ok"])
        self.assertTrue(v.inside([578, 85, 0]))
        self.assertFalse(v.inside([0, 85, 579]))
        self.assertFalse(v.audit([[(v.N, (1, 1, 0))]] * 2)["timing_ok"])
        for bad in (
            s[:1],
            s + [[(v.N, (1, 0, 1))], [(v.N - 1, (1, 1, 0))]],
            [[(v.N, (1, 2, 0))]] * 2,
            [[(v.N + 0.0, (1, 1, 1))]] * 2,
        ):
            with self.assertRaises(ValueError):
                v.audit(bad)


if SCIPY:
    from benchmarks import cd4_zwerger as z


@unittest.skipUnless(SCIPY, "offline matrix flow uses SciPy")
class Inductance(unittest.TestCase):
    def test_units(self):
        f = np.array([[1.0, -7e6], [0.0, 1.0]])
        base = 0.00027
        q = 7e6 * base / 350
        expected = ((math.hypot(q, 2.0) + q) / 2) ** 2
        self.assertAlmostEqual(z.condition(f, base), expected)
        self.assertAlmostEqual(z.condition([[1.0, -7.0], [0.0, 1.0]], base * 1e6), expected)
        with self.assertRaises(ValueError):
            z.condition(f, 0.0)

    def test_consecutive_boxes(self):
        # Each hold fits. Reusing the middle ADC error makes two positive shifts impossible.
        eye = np.eye(2)
        r = np.array([1.3, 0.0])
        start = z.propagate(eye, r, 1.0)
        self.assertTrue(len(start))
        self.assertFalse(len(z.propagate(eye, r, 1.0, start)))
        self.assertTrue(len(z.propagate(eye, -r, 1.0, start)))
        self.assertTrue(len(z.propagate(eye, np.array([2.0, 0]), 1.0)))
        self.assertFalse(len(z.propagate(eye, np.array([2.01, 0]), 1.0)))

    def test_joint_box(self):
        t = math.sqrt(0.5)
        g = np.c_[np.eye(2), [[t, t], [-t, t]]]
        point = np.array([2.0, 2.0])
        self.assertTrue(np.all(np.sum(abs(g), axis=1) > point))
        self.assertAlmostEqual(z.excess(g, point), math.sqrt(2) - 1)
        for i in range(16):
            corner = np.array([1.0 if i & (1 << b) else -1.0 for b in range(4)])
            self.assertLessEqual(z.excess(g, g @ corner), 1e-13)
        self.assertAlmostEqual(z.excess(0 * g, point), 2.0)
        with self.assertRaises(ValueError):
            z.excess(np.ones((2, 3)), point)
        with self.assertRaises(ValueError):
            z.witness([0.001, -0.001], 20, point, point, point, 0.0)
        # Standstill resistive equilibrium contains no information on L.
        for pair in ((1e-4, 2e-4), (0.001, 0.0015)):
            self.assertLessEqual(abs(z.witness(pair, 0.0, point, point, 0.03 * point, 0.0)), 1e-12)

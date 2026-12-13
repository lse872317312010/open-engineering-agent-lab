"""Analytic limits registered before the finite simulation adapter."""

import cmath
import math
import unittest

from binding import BASE, grid, independent, sources


class Identities(unittest.TestCase):
    def test_design(self):
        samples = grid()
        self.assertEqual(len(set(samples.values())), 222)
        self.assertEqual(sum(t.recovery_ticks == 40000 for t in samples.values()), 2)
        self.assertTrue(all(t.bias == "nominal" for t in samples.values() if t.group != "bias"))

    def test_stationary_frame_split_including_saturation(self):
        ref = independent()
        h = BASE["period_s"] / 2
        start = -0.4 + 0.9j
        for hz in (0, 3500 / 3, -700):
            for scale in (0.4, 1):
                g, b, d = ref.plant(BASE, hz, scale)
                for age in (0, 23316, 23317, 25000):
                    left = h - age * 1e-9
                    f, c, p = ref.plant(dict(BASE, period_s=2 * left), hz, scale)
                    a, e, q = ref.plant(dict(BASE, period_s=2 * age * 1e-9), hz, scale)
                    for requested in (2 + 3j, 41 - 38j):
                        V = ref.clip(requested, 48 / math.sqrt(3))
                        full = g * start + b * V + d
                        raw = f * start + c * V + p
                        phase = cmath.exp(-2j * math.pi * hz * left)
                        self.assertLess(abs(a * raw + e * V * phase + q - full), 1e-12)
                        if hz and 0 < age < 25000:
                            self.assertGreater(abs(a * raw + e * V + q - full), 1e-5)
                        if age == 0:
                            self.assertLess(abs(raw - full), 1e-12)
                        if age:
                            self.assertGreater(abs(a * raw - e * V * phase + q - full), 1e-4)
                        if not hz:
                            self.assertEqual(d, 0)
                            self.assertLess(abs(g + BASE["resistance_ohm"] * b - 1), 1e-12)

    def test_supply_and_coils(self):
        src = sources()
        forward, _ = src.loop(3500 / 3, 0.4, 0.4)
        reverse, _ = src.loop(-3500 / 3, 0.4, 0.4)
        nominal, _ = src.loop(3500 / 3, 1, 0.4)
        self.assertGreater(abs(forward.eq - nominal.eq), 1e-6)
        self.assertLess(abs(forward.eq - reverse.eq.conjugate()), 1e-12)
        self.assertEqual(forward.nominal, nominal.nominal)
        for v in (nominal.eq, forward.eq):
            self.assertLess(abs(v), 48 / math.sqrt(3))

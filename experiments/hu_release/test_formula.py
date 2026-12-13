"""Prior analytic limits and control ownership checks."""

import unittest

import numpy as np
from basis import CFG, POLICIES, b, grid, short_task


class Formula(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.v = b.independent()

    def test_matrix(self):
        for hz in (0, -910, 125, 3500 / 3):
            gn, bn, _ = self.v.plant(CFG, hz, 1)
            for scale in (1, 0.4, 0.6, 1.3):
                g, coef, _ = self.v.plant(CFG, hz, scale)
                p = g * g - coef * gn * gn / bn
                q = coef * (g - gn)
                expected = self.v.real_blocks(np.array([[p, q], [0, 0]]))
                if scale == 1:
                    self.assertLess(abs(p) + abs(q), 1e-14)
                for mode in ("hu_return", "hu_return_edge"):
                    check = self.v.Reference(CFG, hz, scale, mode, 1000)
                    np.testing.assert_allclose(check.local_A, expected, atol=2e-14, rtol=0)
                    # Two input choices, check both the zero-word outcome at
                    # matched L and the residual at a mismatched plant.
                    for i, u in ((0.01j, 0.01 + 0.02j), (-0.02 + 0.03j, 0.02j)):
                        x = check.nominal_return.allocate(i, check.eq + u)
                        self.assertEqual(x[2], 1)
                        self.assertLess(abs(x[1] - check.eq), 1e-14)
                        end = g * (g * i + coef * u) + coef * (x[0] - check.eq)
                        self.assertLess(abs(end - p * i - q * u), 1e-13)

    def test_frozen_design(self):
        items = grid()
        orig = b.grid()
        self.assertEqual(len(items) * len(POLICIES), 976)
        for k, t in items.items():
            if t.group == "fresh":
                self.assertEqual(t.hz, -910)
                self.assertEqual(t.pulse_ticks, 61)
            else:
                self.assertEqual(t, orig[k])
        self.assertEqual(CFG["max_horizon_ticks"], 40)

    def test_custom_scoping(self):
        self.assertTrue(short_task(-600, 0.6, 3, 30, 22000, "predicted").predicted)
        for age, profile in ((2, "now"), (30000, "raw"), (0, "oracle")):
            with self.assertRaises(ValueError):
                short_task(125, 1, 5, 37, age, profile)

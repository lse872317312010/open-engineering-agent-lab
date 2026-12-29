"""Interval and signal counterexamples. No archived simulation required."""
import copy
import math
import random
import unittest
from fractions import Fraction

import bounds as b
import continuum
import numpy as np
import panels
import sampled
from scipy.linalg import expm


class Tests(unittest.TestCase):
    def test_box_arithmetic(self):
        rng = random.Random(575)
        for _ in range(90):
            def draw(height, width):
                mid = np.array([[rng.randint(-8*b.Q, 8*b.Q) for _ in range(width)]
                                for _ in range(height)], dtype=object)
                rad = np.array([[rng.randrange(b.Q//2) for _ in range(width)]
                                for _ in range(height)], dtype=object)
                values = np.array([[Fraction(m, b.Q)+Fraction(r*rng.randint(-5, 5), 5*b.Q)
                                    for m, r in zip(u, v, strict=True)]
                                   for u, v in zip(mid, rad, strict=True)], dtype=object)
                return b.Box(mid, rad), values
            a, x = draw(3, 4)
            c, y = draw(4, 3)
            product = (a @ c).divide(37)
            exact = x @ y * Fraction(b.Q, 37)
            self.assertTrue(np.all(abs(exact-product.m) <= product.r))
        with self.assertRaisesRegex(ValueError, "noninteger"):
            b.point([[1.]])
        with self.assertRaisesRegex(ValueError, "Taylor premise"):
            b.powers(b.point([[6*b.Q]]))

    def test_damping_coverage(self):
        key = "100_ipf"
        cells = b.cover(key)
        checked = b.check_cover(key, cells)
        self.assertEqual(checked["ideal_settling_ms_open_closed"]["both"], [44, 49])
        self.assertLess(continuum.midpoint(key, cells[-1])["scaled_transfer_residual"], 1e-10)
        with self.assertRaisesRegex(ValueError, "gap"):
            b.check_cover(key, cells[1:])
        broken = copy.deepcopy(cells)
        broken[0]["motor"]["upper"]["covered_bound_Q"] = "0"
        with self.assertRaisesRegex(ValueError, "certificate"):
            b.check_cover(key, broken)
        corrupt = copy.deepcopy(cells[0])
        corrupt["load"]["lower"]["abs_min_Q"] = str(2*b.Q)
        with self.assertRaisesRegex(ValueError, "outside-time"):
            continuum.midpoint(key, corrupt)

    def test_factorized_limit_and_motor_channel(self):
        for key in b.CASES:
            r, q2, _, _, _, _, _ = b.system_key(key)
            # a=1 is a repeated real pole. Omitting q² from the observable would
            # in general make the IPF motor estimate fail this check.
            a, c, x, _ = b.cascade(r, q2, b.Q, b.Q)
            at_one = expm(a.m.astype(float)/b.Q) @ (x.m.astype(float)/b.Q)
            measured = c.m.astype(float)/b.Q @ at_one
            derivative = a.m.astype(float)/b.Q @ at_one
            expected = at_one[-2]+(math.sqrt(1+r) if key.endswith("ipf") else 1)*derivative[-1]
            np.testing.assert_allclose(measured[0], expected, rtol=1e-12, atol=1e-14)
            if key.endswith("ipf"):
                self.assertGreater(abs(measured[0]-at_one[-2]-derivative[-1]).item(), .001)
            with self.assertRaises(ValueError):
                b.pair_bounds(r, q2, 0, b.Q)

    def test_readback(self):
        data = panels.readings()
        one = data["candidate_sets"]["1"]
        self.assertEqual(len(one["fig14"]), 6)
        self.assertEqual(len(one["all"]), 3)
        for frame in data["panels"].values():
            main = frame["scans"]["128"]
            for phase in ("reference", "disturbance"):
                self.assertGreater(main[phase]["columns_beyond_5pct_by_px"]["3"], 0)
        with self.assertRaisesRegex(ValueError, "insufficient"):
            panels.aliases([(panels.FRAMES[14], [123, 123, 123, 123])], 2)

    def test_history_and_polarity(self):
        for key in ("100_ip", "056_ipf"):
            for mode, q, delay in (("direct", 0., 0), ("diff", 0., 1), ("ticks", 1.5, 0)):
                rows = sampled.native(key, mode, q, delay, count=180)
                expected = sampled.analytic(key, mode, q, delay, count=180)
                np.testing.assert_allclose(rows, expected, rtol=0., atol=1e-7)
                wrong = sampled.analytic(key, mode, q, 1-delay, count=180)
                self.assertGreater(np.max(abs(rows-wrong)), .01)
            with self.assertRaisesRegex(ValueError, "invalid sampling"):
                sampled.native(key, "ticks", 0., 0, count=1)

    def test_retained_tick_checks(self):
        rows = sampled.analytic("100_ip", "diff", 0., 0)
        sampled.metrics(rows, "100_ip", "diff", 0., 0)
        for col in (0, 3, 7, 9, 12):
            changed = rows.copy()
            changed[5, col] += 1e-4
            with self.assertRaises(ValueError):
                sampled.metrics(changed, "100_ip", "diff", 0., 0)


if __name__ == "__main__":
    unittest.main()

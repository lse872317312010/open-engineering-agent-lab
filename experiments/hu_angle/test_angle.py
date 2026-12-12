"""Known sheet knots, independent segments and invalid substitutions. Offline only."""

import unittest

import numpy as np
from law import grid, ohms, plan, ratio_audit


class SheetCases(unittest.TestCase):
    def test_reference(self):
        self.assertEqual(
            [ohms(k, 25) * 1000 for k in ("p6", "typ45", "typ80", "max45")], [20, 26, 24, 32]
        )
        self.assertAlmostEqual(ohms("p6", 125), 0.028)
        self.assertAlmostEqual(ohms("typ45", 37.5), 0.026 * 1.055)
        self.assertAlmostEqual(ohms("typ80", 62.5), 0.024 * 1.13)
        self.assertAlmostEqual(ohms("max45", 150), 0.032 * 1.55)
        self.assertAlmostEqual(ohms("typ45", -25), 0.026 * 0.88)

    def test_interior_and_knots(self):
        t = np.linspace(-25, 150, 701)
        for model in plan["profiles"]:
            z = ratio_audit(model, t)
            np.testing.assert_allclose(z, [ohms(model, x) for x in t], rtol=0, atol=1e-16)
            self.assertTrue(np.all(np.diff(z) > 0))
        for x in (-25.001, 150.001, np.nan, np.inf):
            with self.assertRaises(ValueError):
                ohms("typ45", x)
            with self.assertRaises(ValueError):
                ratio_audit("typ45", np.array([25, x]))
        with self.assertRaises(ValueError):
            ohms("typ30", 25)

    def test_manifest(self):
        rows = grid()
        self.assertEqual(len(rows), 72)
        self.assertEqual(len(set(rows)), 72)
        self.assertTrue(
            all(
                len(grid(a, m, s)) == 4
                for a, m, s in ((0, "p6", -1), (359.999, "typ80", 1), (72.2, "typ45", -1))
            )
        )
        for a in (-1, 360, 0.00001, float("nan")):
            with self.assertRaises(ValueError):
                grid(a, "typ45", 1)


if __name__ == "__main__":
    unittest.main()

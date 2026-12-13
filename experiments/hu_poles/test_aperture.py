"""Fixed exact endpoint and outward-rounding cases for the follow-up."""

import unittest

from enclosures import bounds, classify, isolate, pencil4
from flint import acb, acb_poly, arb


class Enclosures(unittest.TestCase):
    def test_independent_endpoints_and_unknown_age_term(self):
        # g=1/2, A=1, K=1/4 and Q=P=1/4. The structural 0 is separate.
        z = acb_poly([0, 1])
        args = [acb(x) for x in (0.5, 0.25, 1, 2, -0.5, 1.5, 0.25)]
        on = pencil4(*args, acb(0.5), acb(1))
        mid = pencil4(*args, acb(1), acb(0))
        other = pencil4(*args, acb(0.75), acb(0.5))
        # acb_poly equality is identity-based. Compare exact Acb coefficients.
        self.assertEqual(list(on), list(z * (z - 0.25) ** 3))
        self.assertEqual(list(mid), list((z - 0.25) * (z**3 - z**2 + 0.625 * z - 0.0625)))
        self.assertEqual(list(2 * other), list(on + mid))

    def test_roots_need_a_strict_margin(self):
        roots = isolate(acb_poly([-1, 0, 1]))
        self.assertEqual(classify(roots), "unresolved")
        self.assertEqual(classify(isolate(acb_poly([0.5, 0, 1]))), "inside")
        self.assertEqual(classify(isolate(acb_poly([1.25, 0, 1]))), "outside")
        with self.assertRaises(ValueError):
            isolate(acb_poly([1, -2, 1]))

    def test_negative_outward_rounding_and_no_floating_tie(self):
        self.assertEqual(bounds(arb(-2) / 3), [-666666666667, -666666666666])
        self.assertEqual(bounds(arb(1) / 3), [333333333333, 333333333334])
        self.assertEqual(bounds(arb(0)), [0, 0])
        self.assertEqual(bounds(arb(1) - arb(1) / 2**80), [999999999999, 1000000000000])
        self.assertEqual(bounds(arb(1) + arb(1) / 2**80), [1000000000000, 1000000000001])


if __name__ == "__main__":
    unittest.main()

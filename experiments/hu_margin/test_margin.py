"""Pre-specified rejection and boundary examples. No solver needed."""

import unittest

from margin_protocol import axes, claims, decision, noise, verify_inputs


class Tests(unittest.TestCase):
    def test_coverage(self):
        matrix = axes({})
        self.assertEqual(len(set(matrix)), 30)
        self.assertEqual(len(axes({"seed": 67391})), 10)
        self.assertEqual(axes(dict(seed=0, angle=0, direction=-1)), [(0, 0, -1)])
        for args in [
            {"angle": 1},
            {"seed": 42},
            {"seed": -1, "angle": 0, "direction": 1},
            {"seed": 2**32, "angle": 0, "direction": 1},
            *[dict(seed=0, angle=a, direction=1) for a in (360, -1, 0.0001, float("nan"))],
        ]:
            with self.assertRaises(ValueError):
                axes(args)

    def test_sign_spread_and_gate(self):
        self.assertEqual(decision([1, 1], [0, 0], True), "lower")
        self.assertEqual(decision([0, 0], [1, 1], True), "higher")
        self.assertEqual(decision([1, 1], [0, 2], True), "uncertain")
        self.assertEqual(decision([1, 1], [0, 0.5], True), "uncertain")
        self.assertEqual(decision([1, 1], [0, 0], False), "ineligible")
        self.assertEqual(decision([0, 0], [1e-10, 1e-10], True), "uncertain")

    def test_seed(self):
        expected = noise(40423)
        self.assertEqual(
            expected["noise_a"][-1],
            "6e5bedba3b039193ee4f2c46a7a3179383157f3f25156b152f7fe14c176e57e6",
        )
        verify_inputs(40423, expected)
        with self.assertRaises(ValueError):
            verify_inputs(91753, expected)
        with self.assertRaises(ValueError):
            verify_inputs(40423, dict(expected, noise_bus=expected["noise_b"]))

    def test_do_not_pool(self):
        pairs = [dict(seed=s, initial_mdeg=a, direction=d, verdict="lower") for s, a, d in axes({})]
        self.assertTrue(claims(pairs)["forward"]["neighbourhood"])
        pairs[0]["verdict"] = "higher"
        self.assertTrue(claims(pairs)["reverse"]["center"])
        self.assertFalse(claims(pairs)["reverse"]["neighbourhood"])
        for p in pairs:
            if (p["direction"], p["initial_mdeg"], p["seed"]) == (1, 3750, 91753):
                p["verdict"] = "uncertain"
        self.assertFalse(claims(pairs)["forward"]["center"])
        for bad in [pairs[:-1], pairs + [pairs[0]], pairs[1:] + [pairs[-1]]]:
            with self.assertRaises(ValueError):
                claims(bad)


if __name__ == "__main__":
    unittest.main()

import math
import unittest

from benchmarks.classic_singer_input_shaping import (
    equation_model,
    native_end,
    residual,
    run,
    shaper,
)


class SingerDiagnosticTests(unittest.TestCase):
    def test_weights_positive_unity_and_exact_nominal(self):
        m, _ = equation_model()
        for damping in (0, 0.05, 0.2):
            for n in (1, 2, 3):
                seq = shaper(50, damping, n)
                self.assertEqual(len(seq), n + 1)
                self.assertAlmostEqual(sum(a for _, a in seq), 1.0)
                self.assertTrue(all(a > 0 for _, a in seq))
                self.assertLess(residual(seq, 50, damping, m)[1], 1e-12)

    def test_incorrect_endpoint_gain_damping_and_epoch_rejected(self):
        for f, z, n in ((0, 0.05, 1), (50, 1, 3), (50, -0.1, 2), (50, math.nan, 2), (50, 0.05, 9)):
            with self.assertRaises(ValueError):
                shaper(f, z, n)
        for seq in ([(0, 0.4), (1, 0.4)], [(0, 0.5), (0, 0.5)], [(0, 1.1), (1, -0.1)]):
            with self.assertRaises(ValueError):
                residual(seq, 50, 0.05)
        with self.assertRaises(ValueError):
            residual(shaper(50, 0.05, 1), 50, math.nan)

    def test_native_rk4_and_damping(self):
        seq = shaper(50, 0.05, 2)
        expected = residual(seq, 55, 0.1)[1]
        actual, tail, ticks = native_end(seq, 55, 0.1)
        self.assertLess(abs(actual - expected), 1e-7)
        self.assertLess(tail, 1e-7)
        self.assertGreater(ticks, 100)

    def test_complete_scope_and_negatives(self):
        r = run()
        self.assertEqual(r["static_conditions"], 5409)
        self.assertEqual(len(r["native_cases"]), 12)
        self.assertFalse(r["source"]["pdf_byte_identity_checked"])
        self.assertFalse(r["hardware_acceptance"])
        self.assertEqual(r["scientific_acceptance"], "not_evaluated")
        self.assertGreater(r["two_mode_convolution"][1]["first_only"], 0.3)
        self.assertLess(r["two_mode_convolution"][1]["combined"], 1e-12)
        for n in r["timing_and_weight_negatives"]:
            self.assertGreater(n["fixed_1ms_epoch"], 1e-4)
            self.assertGreater(n["wrong_weight_order"], 0.1)


if __name__ == "__main__":
    unittest.main()

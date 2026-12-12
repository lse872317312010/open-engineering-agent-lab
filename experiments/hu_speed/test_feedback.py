"""Analytic boundary checks for the registered sensor and speed adapter."""

import math
import unittest

from feedback import Feedback, encoder_speed, quantize


class BoundaryTests(unittest.TestCase):
    def test_signed_codes_and_clamping(self):
        lsb = 4 / 4096
        for x, expected in [
            (0, 0),
            (lsb / 2, 0),
            (1.5 * lsb, 2),
            (-0.5, -512),
            (3, 2047),
            (-3, -2048),
        ]:
            self.assertEqual(quantize(x, lsb, -2048, 2047), expected)

    def test_encoder_wrap_in_both_directions(self):
        count = 2**18
        for a, b, n in [(count - 2, 3, 5), (3, count - 2, -5), (7, 7, 0)]:
            self.assertAlmostEqual(encoder_speed(a, b, 0.001, count), n * math.tau / count / 0.001)

    def test_speed_step_and_saturation(self):
        speed = Feedback("forward", "speed", "ideal")
        self.assertAlmostEqual(speed.command(0, 6), 0.0)
        self.assertAlmostEqual(speed.command(20, 6), 0.2 / 0.39288)
        self.assertAlmostEqual(speed.command(21, 7), 0.2 / 0.39288)
        self.assertAlmostEqual(speed.command(40, -1), 0.88)
        self.assertAlmostEqual(speed.command(60, 15), -0.88)


if __name__ == "__main__":
    import sys
    from pathlib import Path

    from protocol import bind_sources

    bind_sources(Path(sys.argv.pop(1)))
    unittest.main()

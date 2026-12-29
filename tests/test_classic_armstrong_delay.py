import math
import unittest

from benchmarks import classic_armstrong_delay as arm


class ArmstrongDelay(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.model = arm.load()
        cls.base = dict(
            history=[(-2, .03), (-1, .04), (0, .045), (1, .05)],
            tick=1, delay_ticks=3, period_s=.001, fc=3., fs=8., vs=.06, fv=2.,
        )

    def project(self, **changes):
        return arm.project(self.model, **(self.base | changes))

    def test_exact_delay_and_source_force(self):
        out = self.project()
        ref = 3 + 5 / (1 + (.03 / .06)**2) + 2 * .03
        self.assertAlmostEqual(out["delayed_force"], ref)
        self.assertAlmostEqual(out["friction_power"], .05 * ref)
        self.assertGreater(out["lag_difference"], 0)
        self.assertEqual(self.model.initial_state, {})

    def test_zero_comparator_and_equal_speed_history(self):
        out = self.project(history=[(1, .05)], delay_ticks=0)
        self.assertEqual(out["lag_difference"], 0)
        reverse_history = [(-2, .07), (-1, .06), (0, .055), (1, .05)]
        self.assertGreater(self.project()["delayed_force"],
                           self.project(history=reverse_history)["delayed_force"])

    def test_bad_history_and_clock(self):
        for invalid in [
            dict(history=[(-2, .03), (-1, .04), (1, .045), (1, .05)]),
            dict(history=[(-2, .03), (-1, .04), (0, .045), (2, .05)]),
            dict(history=[(-2, .03), (0, .045), (1, .05)]),
            dict(history=[(-2, .03), (-1, 0), (0, .045), (1, .05)]),
            dict(history=[(-2, .03), (-1, -.04), (0, .045), (1, .05)]),
            dict(history=[(-2, .03), (-1, math.nan), (0, .045), (1, .05)]),
            dict(history=[(-2, .03), (-1, math.inf), (0, .045), (1, .05)]),
            dict(history=[(-2, .03), (-1, .6), (0, .045), (1, .05)]),
            dict(history=[(-2., .03), (-1, .04), (0, .045), (1, .05)]),
            dict(history=[(-2, .03), (-1, True), (0, .045), (1, .05)]),
            dict(delay_ticks=2), dict(delay_ticks=3.), dict(delay_ticks=True),
            dict(period_s=.002), dict(tick=-1), dict(tick=1.), dict(tick=True),
            dict(fs=2.), dict(vs=0), dict(fv=-1), dict(fc=math.nan),
        ]:
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                self.project(**invalid)

    def test_fixture_receipt(self):
        out = arm.check()
        self.assertEqual(out["samples"], 17920)
        self.assertLess(out["max_numeric_difference"], 1e-12)
        self.assertFalse(out["author_reproduction"])
        self.assertFalse(out["hardware_experiment"])


if __name__ == "__main__":
    unittest.main()

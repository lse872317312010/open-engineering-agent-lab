"""Exact controls and counterexamples before extending the drive."""

import unittest

import numpy as np
from clock_check import COUNT, owners, reference, schedule


class ClockTests(unittest.TestCase):
    def test_budget_is_inclusive_only_after_strict_deadline(self):
        from margin import evaluate, interval

        self.assertEqual(interval(), [7001, 20000])
        for a in (7001, 10000, 20000):
            self.assertTrue(evaluate(a)["feasible"])
        self.assertGreater(evaluate(7000)["first_misses"], 0)
        self.assertGreater(evaluate(20001)["unready_adc"], 0)
        self.assertEqual(evaluate(0)["first_misses"], int(reference("joint")["missed"].sum()))
        self.assertEqual(
            evaluate(10000)["minimum_slack_ns"], int(reference("early")["slack_ns"].min())
        )
        for invalid in (1.1, -1, 25001):
            with self.assertRaises(ValueError):
                evaluate(invalid)

    def test_hold_does_not_depend_on_value_change(self):
        z = reference("late")
        z["word_tick"] = np.repeat(np.arange(COUNT), 2) - 1
        z["word_tick"][1::2] += 1 - z["missed"]
        z["word_slot"] = np.full(COUNT * 2, 2)
        z["word_slot"][1::2] = 1 + z["missed"]
        for p in "abc":
            z["compare_" + p] = np.full(COUNT * 2, 2048)
            z["u1" + p] = z["u2" + p] = np.full(COUNT, 2048)
        owners(z)
        z["word_tick"][81] = 40
        with self.assertRaisesRegex(ValueError, "U1 tick"):
            owners(z)

    def test_conversion_and_first_tick(self):
        for profile in ("fixed", "adc", "late", "joint", "early"):
            z = reference(profile)
            schedule(profile, z)
            self.assertEqual(z["adc_time_ns"][0], 0)
            self.assertEqual(z["release_ns"][0], 0)
        self.assertEqual(min(z["slack_ns"]), 3000)
        self.assertFalse(z["missed"].any())
        self.assertEqual(set(z["jitter_ns"]), {-2500, -1250, 0, 1250, 2500})

    def test_ties_and_bursts(self):
        z = reference("joint")
        self.assertEqual(z["compute_ns"][20:81:20].tolist(), [24000, 25000, 28000, 32000])
        self.assertEqual(z["missed"][20:81:20].tolist(), [0, 1, 1, 1])
        self.assertEqual(z["missed"][7220:7225].tolist(), [1, 1, 1, 1, 0])
        z["missed"][40] = 0
        with self.assertRaisesRegex(ValueError, "missed"):
            schedule("joint", z)

    def test_no_restarted_aperture(self):
        z = reference("adc")
        z["adc_time_ns"][13620] = z["adc_time_ns"][0]
        with self.assertRaisesRegex(ValueError, "adc_time"):
            schedule("adc", z)


if __name__ == "__main__":
    unittest.main()

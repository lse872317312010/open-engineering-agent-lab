"""Analytic limits and deliberate wrong heat/voltage assignments. Run in expanded kit."""

import unittest

import numpy as np
from device import Bridge
from ports import FIELDS, check_ports, check_ticks, thermal_residual


class TestDevice(unittest.TestCase):
    def test_bypass_and_zero(self):
        for arm in ("anchor", "series", "both", "feedback", "delayed"):
            dev = Bridge(arm, 1)
            dev.begin(0, 0, 0)
            dev.finish(0)
            self.assertEqual(dev.log[0, 1], 0)
            np.testing.assert_array_equal(dev.log[0, 3:], 25)
        dev = Bridge("anchor", 1)
        dev.begin(0, 3, 4)
        self.assertEqual(dev.buffer[0], 0)
        self.assertEqual(dev.buffer[1], 0)

    def test_sw_charge_sign_and_next_tick(self):
        dev = Bridge("feedback", 2)
        dev.begin(0, 0.3, -0.4)
        self.assertAlmostEqual(dev.buffer[1], 1.2)
        self.assertAlmostEqual(dev.buffer[0], 0.02)
        dev.buffer[2] = 0.0075 * 50e-6
        dev.finish(0)
        dev.begin(1, -0.3, 0.4)
        self.assertAlmostEqual(dev.buffer[1], 1.2)
        tj = dev.log[0, 3]
        self.assertGreater(tj, 25.0)
        self.assertAlmostEqual(dev.buffer[0], 0.02 * (1 + 0.004 * (tj - 25)))
        self.assertGreater(dev.buffer[0], 0.02)
        dev.finish(1)
        thermal_residual(dev.log)
        for change in (0.1, -0.1):
            bad = dev.log.copy()
            bad[0, 3] += change
            with self.assertRaises(ValueError):
                thermal_residual(bad)

    def test_decay_and_frozen_r(self):
        dev = Bridge("both", 1)
        dev.temp[:] = [5.0, 0.0, 0.0]
        dev.begin(0, 0.0, 0.0)
        self.assertAlmostEqual(dev.buffer[0], 0.02)
        dev.finish(0)
        self.assertLess(dev.log[0, 3], 30.0)
        self.assertGreater(dev.log[0, 4], 25.0)

    def test_tick_causality(self):
        dev = Bridge("feedback", 4)
        for k, current in enumerate((0.0, 0.5, 0.35, 0.25)):
            dev.begin(k, current, 0.0)
            dev.buffer[2] = 1.5 * 0.02 * current**2 * 50e-6
            dev.finish(k)
        z = {**dev.channels(), "id": np.array([0.5, 0.35, 0.25, 0.0]), "iq": np.zeros(4)}
        self.assertTrue(all(name in z for name in FIELDS))
        check_ticks("feedback", z)
        for alt in [np.roll(z["leg_ohm"], 1), np.full(4, 0.02)]:
            with self.assertRaisesRegex(ValueError, "resistance"):
                check_ticks("feedback", {**z, "leg_ohm": alt})
        with self.assertRaisesRegex(ValueError, "switching"):
            check_ticks("feedback", {**z, "id": np.roll(z["id"], -1)})

    def test_two_quadrants_and_double_debit(self):
        # m = (+/-0.5, -/+0.25, -/+0.25) A. A leg tied high at Vmid=10 V.
        for sign in (1.0, -1.0):
            ac = sign * 5 - 0.0075
            feed = sign * 0.5 + 0.12
            result = check_ports(10.0, feed, ac, 0.0075, 1.2)
            self.assertLess(result, 1e-12)
            for debit in (-1.2, 0.0075, 1.2):
                with self.assertRaises(ValueError):
                    check_ports(10.0, feed + debit / 10, ac, 0.0075, 1.2)


if __name__ == "__main__":
    unittest.main()

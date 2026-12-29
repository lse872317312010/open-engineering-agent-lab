"""Offline unit, polarity, actuator and failure-boundary tests."""

import math
import unittest

import numpy as np
import wang_checks as checks
import wang_loop as w

from benchmarks.track_e import wang


class ClosedWang(unittest.TestCase):
    def test_unmodified_inner_behavior(self):
        self.assertEqual(w.direct_check(), {"rows":601, "max_abs":0.})

    def test_saturation_and_stationary_vector_delay(self):
        loop = w.CurrentLoop()
        for tick in (0, 1):
            row, cmd = loop.step(tick, 2*w.CONTROL.current_limit_a, 0.)
            self.assertTrue(cmd.current_reference_limited)
            self.assertTrue(cmd.voltage_limited)
            self.assertEqual(cmd.reference_q_a, w.CONTROL.current_limit_a)
            self.assertAlmostEqual(math.hypot(*row[13:15]), tick*w.CONTROL.vdc_v/math.sqrt(3))
        self.assertGreater(loop.x[1], 0.)

    def test_identical_plant_sensor_readouts(self):
        origin = w.Packet(-w.H, *([0.]*8))
        x = np.zeros(9)
        x[2], x[4] = wang.PITCH*83, wang.PITCH
        packet = w.capture(0, x, 0., origin)
        self.assertAlmostEqual(packet.e, 2*wang.PITCH)
        self.assertAlmostEqual(packet.accel, 2*wang.PITCH/w.H**2)
        self.assertAlmostEqual(packet.f, w.MU*packet.accel+w.DAMP*packet.velocity)
        self.assertAlmostEqual(packet.stamp+wang.LINK_S, 40e-6)
        self.assertEqual(w.FIRST_READ, 1)

    def test_sign_forks_and_known_input(self):
        y = np.array([0., 3., 0., 0., 0., 0.])
        p = w.Packet(0., *([0.]*8))
        for label in ("printed", "feed", "oracle", "fig6", "compatible", "pi"):
            expected = {"pi":0., "compatible":3.}.get(label,-3.)
            self.assertAlmostEqual(w.request(w.LAWS[label], y, p)[0]*w.B0, expected)
        # With the same nonzero motor code, only the reversed innovation changes z3' sign.
        p = w.Packet(0., wang.PITCH, *([0.]*7))
        for label, sign in [("feed", 1), ("fig6", -1)]:
            rate = w.regulator_rhs(0., y, law=w.LAWS[label], target=0., packet=p,
                                   drive=0., enable=1.)
            self.assertAlmostEqual(rate[4], sign*w.BETA[2]*wang.PITCH)

    def test_observer_guard_and_tamper(self):
        data = w.simulate("fig6", 100)
        self.assertEqual(data["status"], "observer_guard")
        self.assertLess(len(data["inner"]), w.LOAD_TICK)
        checks.inspect(data)
        for name, k in [("outer", 1), ("outer", 18), ("inner", 10)]:
            changed = data[name].copy()
            changed[2,k] += .001
            with self.assertRaises((ValueError, AssertionError)):
                checks.inspect(data | {name:changed})

    def test_reject_unlabelled_variant(self):
        with self.assertRaisesRegex(ValueError, "unknown"):
            w.simulate("other", 100)


if __name__ == "__main__":
    unittest.main()

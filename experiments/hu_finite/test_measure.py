"""Negative tests for end-inclusive return, pulse direction and modal gates."""

import unittest

import numpy as np
from binding import BASE, grid, sources
from measure import metrics, mode, score
from simulate import trace


class Gates(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.t = grid()["core-007"]
        cls.src = sources()

    def setUp(self):
        self.z = {
            name: np.zeros(self.t.ticks)
            for prefix in ("i", "seen", "mid", "end")
            for name in (prefix + "_d", prefix + "_q")
        }
        r = self.t.release
        self.z["i_q"][r - 19 : r + 1] = self.t.target_a

    def result(self):
        return score(self.t, self.z, BASE["recovery_ticks"])

    def test_true_current_not_reported_current(self):
        self.assertTrue(self.result()["joint"])
        r = self.t.release
        self.z["i_d"][r + 39] = 0.05001
        self.z["i_d"][r + 40] = 0.05
        self.assertEqual(self.result()["settled_ticks"], 40)
        self.assertTrue(self.result()["recovered"])
        self.z["i_d"][r + 40] = 0.05001
        self.assertFalse(self.result()["recovered"])
        self.assertEqual(self.result()["settled_ticks"], 41)
        self.z["end_q"][-1] = -0.051
        self.assertIsNone(self.result()["settled_ticks"])
        self.assertEqual(self.result()["feedback_after_deadline_a"], 0)

    def test_wrong_pulse_and_instant_return(self):
        self.z["i_q"] *= -1
        self.assertFalse(self.result()["delivery"])
        self.z["i_q"].fill(0)
        self.assertEqual(self.result()["settled_ticks"], 0)
        self.assertFalse(self.result()["joint"])

    def test_reachable_is_not_a_control_pass(self):
        t = grid()["core-059"]
        measured = metrics(t, trace(self.src, t))
        self.assertIsNotNone(measured["witness"]["physical_zero_witness_ticks"])
        self.assertFalse(measured["short"]["recovered"])

    def test_quiet_and_clipped_are_not_linear_evidence(self):
        t = grid()["long-000"]
        z = {
            f"{key}_{axis}": np.zeros(t.ticks)
            for key in ("i", "err", "mem", "pending", "raw")
            for axis in "dq"
        }
        z["clip0"] = np.zeros(t.ticks, "u1")
        z["clip1"] = np.ones(t.ticks, "u1")
        self.assertEqual(mode(t, z)["reason"], "unresolved_or_unexcited")
        z["i_d"][t.release] = 1.0
        self.assertEqual(mode(t, z)["reason"], "clipped")
        z["clip1"].fill(0)
        with self.assertRaisesRegex(ValueError, "projection"):
            mode(t, z)

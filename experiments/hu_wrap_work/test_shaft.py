"""Analytical and bookkeeping controls independent of the new physical runs."""

import json
import math
import unittest

import numpy as np
from scope import ONTIME, PROFILES, SINGLE, base, pairing, schedule
from shaft import DAMP, LSB, J, shaft_pair, signed, zero_work

# isort: split
from scipy.interpolate import make_interp_spline


class Work(unittest.TestCase):
    def test_exact_acceleration_reversal_and_drag(self):
        t = np.arange(5, dtype=float) * 0.001
        w = 2 - 1000 * t
        theta = math.tau + 2 * t - 500 * t * t
        load = -0.02
        torque = load + DAMP * w - J * 1000
        zero = np.full_like(w, 0.15)
        b, e = signed(t, theta, w, torque, zero, load)
        self.assertLess(max(e.values()), 1e-14)
        self.assertAlmostEqual(b["kinetic"][2], -0.004)
        self.assertAlmostEqual(b["kinetic"][-1], 0.0)
        self.assertAlmostEqual(b["load"][2], -0.00004)
        self.assertAlmostEqual(b["electromagnetic"][-1], b["drag"][-1])
        self.assertTrue(np.all(np.diff(b["drag"]) >= 0))
        self.assertTrue(np.allclose(b["zero"], 0.15 * (theta - theta[0])))

    def test_signed_full_periods_and_negative_wrap(self):
        c = make_interp_spline(np.arange(91), np.full(91, 2.0), bc_type="periodic")
        angles = np.radians(np.array([-721.0, -360.0, -1.0, 0.0, 360.0, -370.0, 720.0, 721.0]))
        np.testing.assert_allclose(
            zero_work(c, angles), 2 * (angles - angles[0]), rtol=1e-13, atol=1e-14
        )
        y = np.cos(2 * np.pi * np.arange(91) / 90)
        c = make_interp_spline(np.arange(91), y, bc_type="periodic")
        angles = np.radians([359.5, 360, 360.5, -0.5])
        np.testing.assert_allclose(
            zero_work(c, angles), (np.sin(4 * angles) - np.sin(4 * angles[0])) / 4, atol=1e-9
        )

    def test_terminal_cancellation_does_not_mask_bad_prefix(self):
        t = np.arange(4, dtype=float) * 1e-3
        w = np.ones_like(t)
        torque = DAMP * w
        zero = 0 * w
        _, e = signed(t, t, w, torque, zero, 0.0)
        self.assertLess(max(e.values()), 1e-18)
        torque[1] += 0.1
        torque[2] -= 0.1
        with self.assertRaisesRegex(ValueError, "mechanical"):
            signed(t, t, w, torque, zero, 0.0)

    def test_zero_energy_and_one_count_exact(self):
        x = {"angle": np.zeros(2), "electromagnetic": np.zeros(2)}
        y = {"angle": np.array([0.0, LSB]), "electromagnetic": np.zeros(2)}
        self.assertTrue(shaft_pair(x, y, 0.0)["shaft_pass"])
        json.dumps(shaft_pair(x, y, np.float64(1.0)), allow_nan=False)
        y["electromagnetic"][1] = 1e-15
        self.assertFalse(shaft_pair(x, y, 0.0)["shaft_pass"])
        y["angle"][1] *= 1.001
        self.assertFalse(shaft_pair(x, y, 1.0)["shaft_pass"])

    def test_new_lattice_and_deadtime(self):
        from work_study import FINE

        for n in (4, 8, 16, 32):
            for w in (25e-6 / 4096 / n, 1e-9 / n):
                self.assertAlmostEqual(w / FINE.TIME, round(w / FINE.TIME))
            edge = 25e-6 / 4096 / n
            stamps = np.array([edge, edge + 610e-9 / n])
            FINE.endpoints({"edge_end_s": stamps})

    def test_registration(self):
        tasks = schedule()
        self.assertEqual(len(tasks), 144)
        self.assertEqual(sum(base(t) for t in tasks), 120)
        self.assertEqual(sum(t.donor is None for t in tasks), 124)
        for arm in PROFILES:
            p = pairing(ONTIME, arm, 4)
            if arm == SINGLE["arm"]:
                self.assertEqual(p["X"].cell, p["A"].cell)
                self.assertEqual(p["X"].donor, p["D"].cell)
                self.assertEqual(p["Y"].cell, p["D"].cell)
                self.assertEqual(p["Y"].donor, p["A"].cell)
            else:
                self.assertEqual(set(p), set("ARBCD"))

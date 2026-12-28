"""Checks for Zhang's normalized design, plant projection and gain counterexample."""

import math
import unittest
from dataclasses import replace
from importlib.util import find_spec
from unittest.mock import patch

import numpy as np

from benchmarks.track_e import zhang
from benchmarks.track_e.joint import ideal_joint
from oeal.multiphysics import joint_rhs, rk4


class ZhangDesign(unittest.TestCase):
    def test_table3_design_and_boundary(self):
        for a, printed in zhang.TABLE3.items():
            g = zhang.design(.75, a, 1., 1., True)
            np.testing.assert_allclose(
                [g["zeta2"], g["radius_rad_s"], g["td_s"], g["ki_nm_per_rad"]],
                printed[:4], rtol=0, atol=.0005,
            )
            self.assertAlmostEqual(g["kp_nms_per_rad"]**4, 343/64)
            self.assertGreater(g["kp_nms_per_rad"]-printed[-1], 1.)
        self.assertAlmostEqual(zhang.design(16/9, 1., 1., 1., True)["zeta2"], 1.)
        for r, a in ((0, .95), (.75, .59), (1.78, 1), (1, 1.1), (math.nan, .95)):
            with self.assertRaises(ValueError):
                zhang.design(r, a, 1., 1., True)

    def test_lossless_ports(self):
        for bad in (-1, 0, float("nan"), True):
            with self.assertRaises(ValueError):
                ideal_joint(bad, 1., 1.)
        motor, joint = ideal_joint(1., .75, .75)
        # At this state Ts = .75. Aiding paper torque +1.5 => load_nm = -1.5.
        x = [2., 3., 1., -4.]
        rates = joint_rhs(x, motor, joint, 2.75, -1.5)
        np.testing.assert_array_equal(rates, [3., 2., -4., 3.])
        power = x[1]*rates[1] + .75*x[3]*rates[3] + .75*(x[1]-x[3])
        self.assertEqual(power, 2.75*x[1]+1.5*x[3])


@unittest.skipUnless(find_spec("scipy"), "uses existing P6 SciPy independent reference")
class ZhangSimulation(unittest.TestCase):
    def test_figures_and_table6(self):
        record = zhang.probe()
        runs = record["runs"]
        self.assertEqual(len(runs), 29)
        self.assertEqual(sum(n.startswith("table6_") for n in runs), 18)
        for key, run in runs.items():
            with self.subTest(run=key):
                self.assertLess(max(run["max_abs_expm_error"].values()), 2e-6)
                self.assertLess(run["max_scaled_transfer_error"], 1e-10)
                if "plot" in run:
                    self.assertEqual(run["plot"]["within_pixel_band"], not key.endswith("table"))
                samples = dict(zip(zhang.COLUMNS, np.array(run["trace"]["samples"]).T, strict=True))
                time = samples["time_s"]
                np.testing.assert_allclose(time, np.arange(len(time))*run["dt_s"], atol=1e-14)
                np.testing.assert_array_equal(samples["paper_tl_nm"], -samples["load_nm"])
                np.testing.assert_allclose(samples["shaft_nm"], run["ks_nm_per_rad"]*(
                    samples["motor_angle_rad"]-samples["load_angle_rad"]), atol=1e-12)
                np.testing.assert_allclose(samples["command_nm"], samples["integral_nm"] -
                                           run["gains"]["kp_nms_per_rad"] *
                                           samples["motor_speed_rad_s"], atol=1e-12)
                if key.startswith("normalized_100_"):
                    np.testing.assert_array_equal(samples["load_nm"], (time >= 30).astype(float))
                    self.assertLess(samples["load_speed_rad_s"][3001], .991)
                if key.startswith("table6_"):
                    self.assertAlmostEqual(time[-1], .3)
                    self.assertEqual(samples["reference_rad_s"][0], 50.)
                    self.assertEqual(samples["load_nm"].max(), 0.)

    def test_load_sign_clock_and_parasitics(self):
        def reverse(x, motor, joint, tm, load):
            return joint_rhs(x, motor, joint, tm, -load)

        def loss(x, motor, joint, tm, load):
            return joint_rhs(x, motor, replace(joint, damping_nms=.15), tm, load)

        def fast_tick(f, t, x, dt):
            return rk4(f, t, x, 2*dt)

        for name, wrong in (("joint_rhs", reverse), ("joint_rhs", loss), ("rk4", fast_tick)):
            with patch.object(zhang, name, wrong), self.assertRaisesRegex(ValueError, "expm"):
                zhang._case(1., 1., 1., .95, True, disturbance=True)

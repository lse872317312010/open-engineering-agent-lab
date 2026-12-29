"""Small local checks for E modes. No archives or historical sweeps needed."""
import math
import tempfile
import unittest
from fractions import Fraction
from importlib.util import find_spec
from pathlib import Path

import numpy as np

from experiments.track_e_joint import drive as d
from experiments.track_e_modes import analysis, linear, liu, probe, study, wang
from oeal.current_control import CurrentPIState

research = unittest.skipUnless(find_spec("scipy"), "optional E mode research checks")


class Modes(unittest.TestCase):
    def test_native_frame_tangent(self):
        def tick(u):
            q, w, v, i, z, voltage, _, old, new, load = u
            x = np.array([0., i, 0., w, -q/d.N, v/d.N, 25., 25., 25.])
            start = x, CurrentPIState(0., z), (0., voltage), d.ZERO, np.array([new]), old
            _, _, (y, pi, hold, *_) = probe.branch("pi", (.05, .5), 0, 1, load, start)
            return np.array([y[2]-d.N*y[4], y[3], d.N*y[5], y[1], pi.integral_q_v,
                             hold[1], y[2]/d.H, new])

        h = 1e-5
        raw = np.array([(tick(h*x)-tick(-h*x))/(2*h) for x in np.eye(10)]).T
        np.testing.assert_allclose(raw, linear.lift(), atol=1e-11, rtol=1e-11)
        self.assertGreater(abs(raw-linear.lift(0)).max(), .05)
        with self.assertRaises(ValueError):
            linear.lift(20)

    def test_original_dispatch_and_fork(self):
        start = (np.array([0.]*6+[25.]*3), CurrentPIState(), (0., 0.), d.ZERO,
                 np.zeros(1), 0.)
        pre, y, s = probe.branch("pi", None, 0, 28, 0., start)
        tail, z, final = probe.branch("pi", None, 28, 34, 0., s)
        x, outer, terminal, _ = d.run("nominal", "pi", frames=34)
        np.testing.assert_array_equal(np.vstack((pre, tail)), x)
        np.testing.assert_array_equal(np.vstack((y, z)), outer)
        np.testing.assert_array_equal(final[0], terminal)
        opposing = probe.branch("pi", None, 28, 34, .15, s)[0]
        self.assertLess(opposing[1, 6], tail[1, 6])

    def test_schur_domains(self):
        cases = liu.result()
        self.assertEqual(cases["upper_open_fs"]["50"], [70849737787081, 70849737787082])
        self.assertEqual(cases["upper_open_fs"]["127700"], [3400872281107, 3400872281108])
        for row in cases["cycles"]:
            self.assertEqual(row["attracting"], row["large"])
            self.assertEqual(row["attracting"], row["return_radius"] < 1)
        a = cases["cycles"][0]
        self.assertAlmostEqual(a["abs_h_rad_s"], .002421980472417, places=13)
        self.assertGreater(a["local_efold_s"], 20.)
        h, r = liu.step(127700, .001, 1/441, 130/441)
        self.assertAlmostEqual(h, -1/441)
        self.assertAlmostEqual(r, -130/441)
        self.assertFalse(liu.schur(127700, Fraction(4, 1000)))
        with self.assertRaises(ValueError):
            liu.schur(50, 0)
        with self.assertRaises(ValueError):
            linear.model("modified")

    def test_driven_observer_and_bad_time(self):
        y = np.zeros((6, 19))
        y[:, 7] = np.arange(6)*.01
        for i in range(5):
            h, r = liu.step(50, .001, y[i, 17]-y[i, 7], y[i, 18])
            y[i+1, 17:] = h+y[i, 7], r
        z = analysis.sampled_cycle(y)
        self.assertAlmostEqual(z["forcing_rad_s"], .01)
        y[:, 7] = np.roll(y[:, 7], 1)
        with self.assertRaises(ValueError):
            analysis.sampled_cycle(y)

    def test_signed_terms(self):
        memory = np.array([.1, .01, 2., 5.])
        for law, expected in (("w29", 2), ("w29_alt", -2), ("w_sign", -8), ("w_sense", 0)):
            u, _ = linear.request(law, memory, (0., 2., 3.), d.ZERO)
            self.assertAlmostEqual((u-.1)/d.JM, expected)
        with self.assertRaises(ValueError):
            linear.request("w_sense", memory, (0., 0., 0.), d.ZERO, (.1, .1))
        a = linear.model("w29")[0]
        self.assertGreater(linear.radius(a), 1.001)
        self.assertLess(linear.radius(linear.model("w29", rigid=True)[0]), 1.)
        b = linear.model("w29_alt")[0]
        np.testing.assert_allclose(b, linear.model("w_sign")[0], atol=1e-12)
        self.assertLess(linear.radius(b), 1.)
        high, low = wang.harmonics()["free"], wang.harmonics()["low"]
        self.assertLess(high["plus"], high["minus"])
        self.assertGreater(low["plus"], low["minus"])

    def test_transport_limit(self):
        a, _, u, c = linear.model("ipf")
        self.assertLess(linear.radius(linear.delay(a, u, c, 9)), 1.)
        self.assertGreater(linear.radius(linear.delay(a, u, c, 10)), 1.)
        self.assertAlmostEqual(linear.modes(linear.model("w29"))[0]["hz"], 9.38836, places=4)

    def test_truncated_holdout(self):
        t = np.arange(400)*.001
        rate = -2+2j*math.pi*8
        x = np.exp(rate*t)
        wl = d.K/(d.JL*rate)*x
        data = np.array([x, wl+rate*x, wl]).real.T
        good = analysis.ringdown(data, 2)
        self.assertAlmostEqual(good["hz"], 8.)
        self.assertLess(good["motor_holdout"], 1e-10)
        data[300:, 1] *= -1
        bad = analysis.ringdown(data, 2)
        self.assertEqual(good["hz"], bad["hz"])
        self.assertAlmostEqual(bad["motor_holdout"], 2.)

    def test_inputs_and_boundaries(self):
        self.assertEqual(len(probe.NEW), 6)
        self.assertEqual({k for entries in analysis.PAPERS.values() for k in entries},
                         set(probe.NEW) | set(analysis.HIST))
        self.assertFalse(study.parent.SCOPE["author_reproduction"])
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp)/"other.zip"
            path.write_bytes(b"substitution")
            with self.assertRaisesRegex(ValueError, "different E-Joint archive"):
                next(study.archive(path))

    @research
    def test_matched_first_crossing(self):
        designs = probe.design()
        for name in probe.TARGETS:
            item = designs[name]
            model = linear.model(item["law"], item["gains"])
            curves = linear.crossings(model)
            self.assertAlmostEqual(curves[0], item["first_hz"], places=8)
            self.assertEqual(len(curves), 3)
            self.assertAlmostEqual(abs(linear.response(model, curves[0])[0, 1])**2, .5)
        self.assertIsNone(linear.describe("w29")["motor_hz"])
        self.assertLess(abs(linear.lift()-linear.lift(exact=True)).max(), 3e-9)

    @research
    def test_continuous_and_sampled_limits(self):
        data = analysis.constraints()
        self.assertAlmostEqual(data["zhang"]["design_kp"]**4, 343/64)
        self.assertTrue(all(r["hurwitz_gap"] > 0 for r in data["zhang"]["table3"]))
        self.assertAlmostEqual(data["wang_sign"]["crossing"], .713681, places=5)
        self.assertAlmostEqual(analysis.ideal_dob()["edges"][0]["zero_a_crossing_per_s"],
                               40.79422676, places=7)

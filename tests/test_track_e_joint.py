"""Bounded joint tests. Only local matrix-reference tests require the research extra."""
import math
import tempfile
import unittest
from importlib.util import find_spec
from pathlib import Path

import numpy as np

from experiments.track_e_joint import drive as d
from experiments.track_e_joint import metrics, reference, study
from oeal.multiphysics import joint_rhs


class Joint(unittest.TestCase):
    def test_plan_scope_and_history(self):
        jobs = d.plan(d.PAPERS)
        self.assertEqual(len(jobs), 66)
        self.assertEqual(study.sha(study.HISTORY), study.ARCHIVE_SHA)
        for p in d.PAPERS:
            self.assertTrue(set(d.plan([p])) <= set(jobs))
            for case in d.CASES:
                self.assertIn((case, d.BASELINES[p]), jobs)
                self.assertIn((case, study.PRINCIPAL[p]), jobs)
        self.assertFalse(study.SCOPE["author_reproduction"])
        self.assertFalse(study.SCOPE["hardware_experiment"])
        self.assertEqual(study.SCOPE["scientific_acceptance"], "not_evaluated")

    def test_native_equivalence_and_load_polarity(self):
        self.assertEqual(d.native_check(), dict(states=9, samples=301, max_abs=0.))
        x = np.array([0., 10., -.039/81, 10./81])
        rates = joint_rhs(x, d.MOTOR, d.JOINT, .15, 12.15)
        np.testing.assert_allclose(rates, [10., 0., 10./81, 0.], atol=1e-12)
        flipped = joint_rhs(x, d.MOTOR, d.JOINT, .15, -12.15)
        self.assertAlmostEqual(flipped[3]*81, .3/.00285)

    def test_zhang_filter_and_domain(self):
        z = study.component("zhang")
        self.assertAlmostEqual(z["normalized_kp_over_jm"], 1.5215230518)
        self.assertEqual(z["table3"], .521)
        with self.assertRaises(ValueError):
            d.zhang.design(2*d.JL/d.JM, .95, 1., 1., True)
        for name, tick in (("ip", 1), ("ipf", 2)):
            state = np.zeros(4)
            torque = []
            for _ in range(3):
                row, state = d.control(name, state, (0., 1., 0.), d.ZERO, d.CASES["nominal"])
                torque.append(row[2])
            self.assertEqual(torque[:tick], [0.]*tick)
            self.assertGreater(torque[tick], 0.)

    def test_liu_ports_and_period_two(self):
        theta, w, a = d.reference(95)
        p = d.ZERO._replace(theta=theta, speed=w)
        row, _ = d.control("modified", np.zeros(4), (theta, w, a), p, d.CASES["nominal"])
        self.assertAlmostEqual(row[2]/d.KT, .674860644, places=8)
        self.assertNotAlmostEqual(row[2]/d.KT, (a+.3*w)/314)
        g = study.component("liu")
        self.assertEqual(g["zero_input_h_r"][1], ["1/441", "130/441"])
        p = d.ZERO._replace(torque=-.315*15)
        _, a1 = d.control("modified", np.zeros(4), (4., 10., 0.), p, d.CASES["nominal"])
        _, a2 = d.control("reference_iq", np.zeros(4), (4., 10., 0.), p, d.CASES["nominal"])
        self.assertLess(a1[1], 0.)
        self.assertGreater(a2[1], 0.)

    def test_wang_conditional_signs_and_guard(self):
        out = study.component("wang")["harmonics"]
        self.assertEqual(out[0]["squared_relative_error"], "11773/50653")
        self.assertGreater(out[-1]["relative_limsup"], .03)
        y = np.array([0., 0., 0., 3.])
        p = d.ZERO._replace(accel=10.)
        for law, normalized in [("w29", 1.), ("w29_alt", -1.), ("w29_split", 2.), ("w28", 2.)]:
            row, _ = d.control(law, y, (0., 0., 2.), p, d.CASES["nominal"])
            self.assertAlmostEqual(row[2]/d.JM, normalized)
        raw, outer, _, stop = d.run("nominal", "wfig6", frames=85)
        self.assertEqual(stop, "observer_guard")
        self.assertEqual(len(raw), (len(outer)-1)*20+2)
        self.assertGreater(abs(outer[-1, 12]-raw[-1, 4]), d.GUARD)

    def test_kahsay_equilibrium_and_frozen_memory(self):
        self.assertEqual(study.component("kahsay")["drawn_hat_nm"], 0.)
        seed = np.array([.4, 0., 0., 0.])
        for case, error, enabled in [("limited", 1., 0.), ("windup", 1., 1.),
                                      ("limited", -.1, 1.)]:
            row, state = d.control("pi", seed, (0., error, 0.), d.ZERO, d.CASES[case])
            self.assertAlmostEqual(row[3], .23625)
            self.assertEqual(row[4], enabled)
            self.assertAlmostEqual(state[0], .4+enabled*.001*1.2184*error)

    def test_feasible_region(self):
        nominal, overload, low = (metrics.equilibrium(d.CASES[n])
                                  for n in ("nominal", "overload", "low_bus"))
        self.assertAlmostEqual(nominal["needed_a"], 10/21)
        self.assertAlmostEqual(nominal["needed_v"], 2.243015665)
        self.assertIsNone(overload["max_speed_rad_s"])
        self.assertIsNone(low["max_opposing_nm"])
        w = 7*low["max_speed_rad_s"]
        q = low["needed_a"]
        self.assertAlmostEqual(math.hypot(.0008*w*q, .3*q+.03*w), math.sqrt(3))

    def test_csv_and_bad_pair(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)/"inner.csv"
            path.write_text("time_s,iq_a\n0,0\n")
            with self.assertRaises(ValueError):
                study.read_csv(path, d.INNER)
            with self.assertRaises(ValueError):
                study.comparison(Path(tmp), {k: dict(common_inputs_sha256=k)
                                             for k in ("a", "b")}, "a", "b")

    @unittest.skipUnless(find_spec("scipy"), "research SciPy reference")
    def test_equations_all_branches(self):
        for case, law in d.plan(d.PAPERS):
            if case == "nominal":
                with self.subTest(law=law):
                    rows = d.run(case, law, frames=30)
                    reference.audit(case, law, *rows, frames=30)

    @unittest.skipUnless(find_spec("scipy"), "research SciPy reference")
    def test_tamper(self):
        a, b, x, status = d.run("limited", "w29", frames=40)
        reference.audit("limited", "w29", a, b, x, status, frames=40)
        for i, name in enumerate(("time_s", "load_nm", "held_alpha_v", "integral_q_v",
                                  "case_c", "winding_c", "motor_rad_s", "capture_s",
                                  "output_code_rad", "request_nm", "enabled", "z3_rad_s2")):
            raw, cols = (a, d.INNER) if i < 7 else (b, d.columns("w29"))
            old = raw[-2, cols.index(name)]
            raw[-2, cols.index(name)] = old+1.
            with self.subTest(name=name), self.assertRaises(ValueError):
                reference.audit("limited", "w29", a, b, x, status, frames=40)
            raw[-2, cols.index(name)] = old
        with self.assertRaises(ValueError):
            reference.audit("limited", "w29", a, b, x, "observer_guard", frames=40)

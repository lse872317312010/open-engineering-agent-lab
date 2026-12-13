"""Longer holding time cannot overwrite a short-window failure."""

import copy
import json
import unittest

import numpy as np
from acquisition import ROOT
from dwell import deck, selected
from dwell_review import compare_length, resolution
from fixture import cases
from measure import analyze_cycle


class Dwell(unittest.TestCase):
    def test_inputs(self):
        self.assertEqual(len(selected()), 10)
        self.assertEqual(sum(c["target_a"] == 0.05 for c in selected()), 8)
        self.assertEqual(sum(c["anchor"] for c in selected()), 1)
        for h in (50, 100, 200, 1600):
            with self.assertRaises(ValueError):
                deck(selected()[0], 12.5, h)
        with self.assertRaises(ValueError):
            deck(cases()[10], 50, 400)

    def test_exact_dwell(self):
        for h in (100, 400, 800):
            t = np.linspace(0, 2 * h, 40 * h + 1)
            a = 25

            def pulse(start, slew, top, t=t, h=h):
                return np.interp(
                    t, [start, start + slew, start + h, start + h + slew], [0, top, top, 0]
                )

            c = dict(supply_v=10.0, load_ohm=5.0, gate_ohm=2.0, gate_v=4.5)
            vg = pulse(a, 2, 4.5)
            vd = 10 - pulse(a + 5, 4, 9.8)
            cmd = pulse(a, 1, 4.5)
            q = dict(
                time_ns=t,
                gate_v=vg,
                drain_v=vd,
                command_v=cmd,
                gate_a=(cmd - vg) / 2,
                drain_a=(10 - vd) / 5,
            )
            s = analyze_cycle(c, q, 0, h)
            self.assertAlmostEqual(s["td_off_ns"], 5.2)
            self.assertAlmostEqual(s["fall_ns"], 3.2)
            self.assertAlmostEqual(s["steady_nj"], 0.2 * 1.96 * h)
            self.assertLess(s["max_abs_residual_nj"], 1e-9)
            self.assertAlmostEqual(s["windows"]["tail"]["drain_v"], 10.0)

    def test_vetoes(self):
        marks = json.loads((ROOT / "evidence/review.json").read_bytes())
        r = next(m for m in marks["cases"] if m["cell"]["anchor"])
        self.assertTrue(resolution(r)["passed"])
        self.assertTrue(compare_length(r, r)["passed"])
        for key, value in (
            ("off_gap_v", -0.01),
            ("window_pp_v", 0.1),
            ("excess_nj", -0.0001),
            ("missing", ["off_d90"]),
        ):
            bad = copy.deepcopy(r)
            bad["coarse"]["second"][key] = value
            self.assertFalse(resolution(bad)["passed"])
        for key, value in (("td_on_ns", None), ("fall_ns", 10.0), ("excess_nj", 0.01)):
            bad = copy.deepcopy(r)
            bad["fine"]["second"][key] = value
            self.assertFalse(compare_length(bad, r)["passed"])

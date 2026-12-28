"""Source-bound and stateful tests of the dynamic sign and timing experiment."""

import copy
import math
import unittest

import numpy as np

from benchmarks import he_delta as d
from oeal.algorithm_model import compile_model


class DynamicDelta(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.src = d.source()
        cls.data = d.he.acquire(2000, periods=80)[0]
        cls.w = math.tau*(2000*d.he.P/60)

    def ticks(self, rule, **opts):
        return list(d.schedule(self.data, self.w, rule, **opts))

    def model(self, rule):
        return compile_model(d.specification(self.src, rule), self.src)

    def test_independent_reference_per_axis_and_freeze(self):
        for mode in ("half", "row", "pair", "carry", "frozen"):
            rule = d.Rule(mode)
            model = self.model(rule)
            inputs = self.ticks(rule)
            expected, stopped, batch, _ = d.reference(inputs, rule)
            self.assertIsNone(stopped)
            state = model.initial_state
            for p, ref in zip(inputs, expected, strict=True):
                out = model.step(p, state)
                if not p["valid"]:
                    self.assertEqual(state, out["state"])
                state = out["state"]
                for j, (truth, _, y, _) in enumerate(ref):
                    actual = [out["signals"][f"r{j}w{k}"] for k in range(3)]
                    np.testing.assert_allclose(actual, truth, atol=1e-6, rtol=1e-8)
                    self.assertAlmostEqual(out["signals"][f"r{j}y"], y, places=8)
            np.testing.assert_allclose(actual, batch, atol=1e-6, rtol=1e-8)

    def test_sign_mirror_covariance_and_cache_all_ticks(self):
        for schedule in ("half", "pair", "row", "carry"):
            rule = d.Rule(schedule, seed=-1)
            a, b = self.model(rule), self.model(d.Rule(schedule, column=-1, residual=-1))
            sa, sb = a.initial_state, b.initial_state
            for sample in self.ticks(rule):
                xa, xb = a.step(sample, sa), b.step(sample, sb)
                sa, sb = xa["state"], xb["state"]
                for key, value in sa.items():
                    sign = -1 if key in ("w2", "l2", "p02", "p12") else 1
                    self.assertAlmostEqual(value, sign*sb[key])
                for key in ("r0err", "r1err", "r0den", "r1den", "r0y", "r1y"):
                    self.assertEqual(xa["signals"][key], xb["signals"][key])

    def test_series_boundary_and_cell_orientation(self):
        for rule in (d.Rule(), d.PHYSICAL):
            model = self.model(rule)
            p = next(p for p in self.ticks(rule) if p["valid"])
            for a in np.linspace(-2., 2., 17):
                state = model.initial_state
                state["l0"] = float(a/p["tau"])
                actual = model.step(p, state)["signals"]
                ref = d._correction(p, [state["l"+str(i)] for i in range(3)], rule)
                self.assertLess(abs(complex(actual["lagd"], actual["lagq"])-ref), 2e-11)

    def test_eight_windows_are_distinct_and_prefix_is_guarded(self):
        from itertools import product

        rule = d.Rule()
        grid = set()
        for v in product("Th", repeat=3):
            a, b = self.ticks(rule, timing="".join(v))[:2]
            grid.add((a["ct"], a["tau"], a["tr"]))
            self.assertEqual((b["tau"], b["tr"]), (d.H, d.H))
        self.assertEqual(len(grid), 8)
        trace, stop, _, _ = d.reference(self.ticks(rule, timing="TTh"), rule)
        self.assertEqual(len(trace), stop["half_index"])
        self.assertGreater(abs(stop["sigma_tau"]), 2)
        with self.assertRaises(ValueError):
            self.ticks(rule, gate="unguarded")
        with self.assertRaises(ValueError):
            self.ticks(rule, timing="invalid")
        with self.assertRaises(ValueError):
            d.Rule("future")

    def test_witness_passes_both_gate_clocks_and_contradicts_positive_flux(self):
        for rpm in (500, 1000, 1500, 2000):
            _, info = d.witness(rpm)
            self.assertEqual(info["rank"], 3)
            self.assertGreater(min(info["minima_minus_T_A"]+info["minima_minus_h_A"]), 0)
            self.assertLess(info["first_q_native_A"], 0)
            self.assertGreater(info["first_q_J6_7_A"], 0)
            self.assertLess(info["first_q_J4_A"], 0)
            self.assertEqual(bool(info["phase_crossing_brackets_s"]), rpm == 2000)
            self.assertAlmostEqual(info["first_q_native_A"], info["first_q_analytic_A"], 9)
            self.assertTrue(0 < info["fixed_RL_scalar_contraction"] < 1)

    def test_units_and_source_are_not_optional(self):
        spec = d.specification(self.src, d.Rule())
        bad = copy.deepcopy(spec)
        next(v for v in bad["equations"] if v["name"] == "r0a0")["expr"] = "valid*xd"
        with self.assertRaises(ValueError):
            compile_model(bad, self.src)
        bad = copy.deepcopy(spec)
        bad["source_sha256"] = d.he.SOURCE_HASH
        with self.assertRaises(ValueError):
            compile_model(bad, self.src)

"""Differentiate observed voltages, the stored state and effective feedback."""

import unittest

import numpy as np

from benchmarks import yuan_pin_probe as p
from oeal.algorithm_model import compile_model


class SaturationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.src = p.source()
        cls.models = {m: compile_model(p.specification(cls.src, 500., m), cls.src)
                      for m in p.MODES}

    def test_pre_limit_preview_is_acyclic(self):
        for m in self.models.values():
            old = m.initial_state
            a = dict(refd=.34, refq=3., id=.25, iq=1., satd=0., satq=0.)
            b = a | dict(satd=20., satq=75.)
            self.assertEqual(m.step(a, old)["outputs"], m.step(b, old)["outputs"])
            self.assertEqual(old, m.initial_state)

    def test_unsaturated_equivalence_uninformative(self):
        traces = []
        for mode in ("pre", "pin_post", "junction"):
            _, trace, _, info = p.simulate(self.models[mode], 500., mode, "clear", 125)
            traces.append(trace)
            self.assertEqual(info["fit"]["rank"], 0)
            self.assertIsNone(info["fit"]["early"])
            self.assertEqual(info["clipped"], 0)
        np.testing.assert_array_equal(traces[0], traces[1])
        np.testing.assert_array_equal(traces[0], traces[2])

    def test_isolated_clip_symbolic_columns_and_storage(self):
        for mode in p.MODES:
            model = self.models[mode]
            state = model.initial_state
            rows, raw = [], []
            for k in range(5):
                point = dict(refd=0., refq=1., id=0., iq=1., satd=0., satq=0.)
                u = p.phasor(model.step(point, state)["outputs"], "u_")
                sat = u+(1.3-1.2j) if k == 0 else u
                point.update(satd=sat.real, satq=sat.imag)
                state = model.step(point, state)["state"]
                rows.append(point)
                raw.append(u)
            early = p.infer(500., rows, raw)
            self.assertEqual(early["rank"], 3)
            self.assertEqual(early["four_column_rank"], 3)
            values = [complex(*z) for z in early["early"]["fit_re_im"]]
            gi, gn, m, d = p.gains(500., mode)
            np.testing.assert_allclose(values, [gi, gn, p.SIG*m+d], atol=1e-10)
            self.assertLess(early["early"]["determinant_relative_error"], 1e-10)
            self.assertLess(p.infer(500., rows[:3], raw[:3])["rank"], 3)

    def test_indistinguishable_externally(self):
        traces = []
        for mode in ("junction", "post"):
            _, trace, _, info = p.simulate(self.models[mode], 500., mode, "short", 125)
            self.assertGreater(info["clipped"], 0)
            traces.append(trace)
        np.testing.assert_allclose(traces[0][:, 4:10], traces[1][:, 4:10], atol=1e-10)
        self.assertGreater(np.max(np.abs(traces[0][:, 15:17]-traces[1][:, 15:17])), 1)

    def test_rejection_is_a_result(self):
        _, _, _, info = p.simulate(self.models["integral"], 500., "integral", "held", 140)
        self.assertGreater(info["growth"]["radius"], 1.)
        self.assertLess(info["growth"]["first_crossing"], 140)
        self.assertEqual(info["status"], "failed_internal_growth")
        self.assertLess(info["max_current_error_A"], p.y.TOL_A)
        self.assertLess(info["max_sat_v"], info["limit_v"]+1e-9)
        with self.assertRaises(ValueError):
            p.gains(500., "author")
        with self.assertRaises(ValueError):
            p.equilibrium(3000.)

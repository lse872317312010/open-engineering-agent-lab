import os
import unittest
from pathlib import Path

from benchmarks import frontier_kang_svs as svs
from benchmarks.kang_svs_dynamic import native, reference, rounded, run, source_intake


class TestKangDynamic(unittest.TestCase):
    def test_direct_equations_and_pole_convention(self):
        native_d = native([500.0, 4.0, -2.0], -180.0, 100.0, 4.0)
        source_d = rounded([500.0, 4.0, -2.0], -180.0, 100.0, 4.0)
        self.assertLess(max(abs(native_d - source_d)), 2.0)
        d, q, t, _ = reference("SVS", 4.5, 500, 196.7)
        self.assertLess(t, 4.5)
        self.assertAlmostEqual(svs.KT * svs.sal(svs.MODELS[0], d) * q, t)
        self.assertLessEqual(d * d + q * q, 36 + 1e-8)
        with self.assertRaises(ValueError):
            run("sag", "SVS", "unknown", limit=1)

    def test_actual_nominal_load_and_conditional_negative(self):
        load = run("load", "SVS", "native")
        self.assertLess(abs(load["metrics"][0] - 40.52), 0.01)
        self.assertEqual(load["metrics"][2], 0.0)
        sag = run("sag", "SVS", "native", lq_scale=0.9)
        self.assertGreater(sag["metrics"][1], 0.5)
        self.assertGreater(sag["metrics"][2], 0.0)
        self.assertIsNone(sag["source_metrics"])

    @unittest.skipUnless(os.getenv("KANG_DYNAMIC_SOURCE"), "exact local source unavailable")
    def test_source(self):
        d = Path(os.environ["KANG_DYNAMIC_SOURCE"])
        self.assertEqual(
            svs.source(d)["make_svs_figures_5_7.m"],
            "1513a28d296a33dcbc6c6e34e23bbd682e4a44bc4af177cfc0f1e0158daf58e4",
        )
        intake = source_intake(d)
        self.assertEqual(intake["status"], "rejected")
        self.assertEqual(len(intake["control_glyphs"]), 19)

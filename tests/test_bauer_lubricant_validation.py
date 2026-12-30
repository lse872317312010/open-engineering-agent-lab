"""Bauer exact public measured validation, optional SciPy accelerated affine replay."""
import importlib.util
import os
import tempfile
import unittest
from pathlib import Path

from benchmarks import bauer_lubricant_validation as m

LOCAL=os.getenv("OEAL_BAUER_VALIDATION_ROOT")
SCIPY=bool(importlib.util.find_spec("scipy"))


class BauerValidationTests(unittest.TestCase):
    def test_no_clobber(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d).resolve()/"result"
            m.publish(p,b"checked",False)
            m.publish(p,b"checked",True)
            with self.assertRaises(ValueError):
                m.publish(p,b"changed",False)
            with self.assertRaises(ValueError):
                m.publish(p,b"changed",True)

    @unittest.skipUnless(LOCAL,"exact local source assets absent")
    def test_actual_source_registry_and_cadence(self):
        self.assertEqual(len(m.registry(LOCAL)),8)
        for fid, row in m.FILES.items():
            a=m.read(LOCAL,fid)
            self.assertEqual(len(a),row[-2])

    @unittest.skipUnless(LOCAL and SCIPY,"exact local assets and optional SciPy required")
    def test_actual_all_validation(self):
        r=m.analyze(LOCAL)
        self.assertEqual(r["complete_validation_file_count"],8)
        self.assertEqual(r["measured_intervals"],4348800)
        self.assertEqual(r["native_equivalent_intervals_four_modes"],17395200)
        self.assertEqual(sorted(set(v["period_s"] for v in r["results"])),[.0025,.025,.1])
        self.assertTrue(all(v["negative_power_rows"]==0 for v in r["results"]))
        self.assertLess(max(k["native_vs_exact_ZOH_max_K"] for v in r["results"]
                            for k in v["replay_checks"].values()),1e-6)
        self.assertLess(max(k["native_direct_max_K"] for v in r["results"]
                            for k in v["replay_checks"].values()),1e-8)
        self.assertAlmostEqual(r["aggregates"]["model_correct"]["sample_weighted_mae_K"][0],
                               .89565733325,places=5)
        self.assertAlmostEqual(r["aggregates"]["luenberger_correct"]["sample_weighted_mae_K"][0],
                               1.31625963799,places=5)
        cool=next(v for v in r["results"] if v["scenario"]=="cool-down")
        self.assertGreater(cool["measured_energy_abs_J"],140)
        self.assertLess(cool["metrics"]["luenberger_correct"]["mae_K"][0],
                        cool["metrics"]["model_correct"]["mae_K"][0])
        self.assertIn("model_zero_power_cooldown",cool["replay_checks"])
        for k in ("source_table_II_exact_reproduced","original_Kalman_reproduced",
                  "source_model_refit","cooldown_motor_enable_measured",
                  "native_direct_every_interval","hardware_acceptance","full_paper_acceptance"):
            self.assertFalse(r[k])

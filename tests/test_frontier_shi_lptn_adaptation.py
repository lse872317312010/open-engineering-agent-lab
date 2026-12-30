"""Portable Shi source-formula and native thermal sensitivity checks."""

import importlib.util
import os
import tempfile
import unittest
from pathlib import Path

import numpy as np

from benchmarks import frontier_shi_lptn_adaptation as s


class ShiTests(unittest.TestCase):
    def test_weighting(self):
        w=s.weights(180)
        self.assertEqual(w.shape,(180,))
        self.assertGreater(w[0],0.)
        self.assertEqual(w[-1],1.)
        self.assertTrue(np.all(np.diff(w)>0.))

    @unittest.skipUnless(importlib.util.find_spec("scipy"), "optional SciPy optimizer")
    def test_native_analytic_sensitivity_and_negatives(self):
        r=s.audit()
        self.assertEqual(r["source_network_nodes"],39)
        self.assertEqual(r["representative_native_thermal_states"],3)
        self.assertEqual(r["representative_native_sensitivity_ticks"],2520)
        self.assertEqual(len(r["sensitivity_cases"]),6)
        for c in r["sensitivity_cases"]:
            self.assertLess(c["analytic_sensitivity_max_abs"],1e-6)
            self.assertLess(c["analytic_objective_gradient_relative_error"],1e-6)
            self.assertTrue(c["literal_eq34_left_weight_rejected"])
            self.assertLess(c["source_objective_orientation_difference"],1e-8)
            self.assertLess(c["first_order_with_baseline_error"],
                            c["first_order_absolute_without_baseline_error"])
        self.assertGreater(max(c["omitted_loss_feedback_chain_max_difference"]
                              for c in r["sensitivity_cases"]),.1)
        a,b=r["representative_single_R_schedules"]
        self.assertTrue(a["within_0p05_K_per_W"])
        self.assertFalse(b["within_0p05_K_per_W"])
        self.assertAlmostEqual(a["final_R_K_per_W"],9.1,places=5)
        self.assertLess(b["final_R_K_per_W"],9.05)
        self.assertLess(r["representative_capacity_steady_max_K_per_JK"],1e-10)
        self.assertGreater(r["representative_capacity_dynamic_max_K_per_JK"],1e-5)
        self.assertFalse(r["source_39_node_parameters_complete"])
        self.assertFalse(r["source_full_SQP_rerun"])
        self.assertFalse(r["hardware_acceptance"])

    def test_source_identity_guard(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"bad.pdf"
            with self.assertRaisesRegex(ValueError,"wrong size"):
                s.source(p)
            with p.open("wb") as f:
                f.truncate(5572430)
            with self.assertRaisesRegex(ValueError,"source PDF identity"):
                s.source(p)
            link=Path(d)/"linked.pdf"
            link.symlink_to(p)
            with self.assertRaisesRegex(ValueError,"linked"):
                s.source(link)

    @unittest.skipUnless(os.getenv("OEAL_SHI_PDF"),"operator-local exact PDF absent")
    def test_exact_source(self):
        s.source(os.environ["OEAL_SHI_PDF"])


if __name__=="__main__":
    unittest.main()

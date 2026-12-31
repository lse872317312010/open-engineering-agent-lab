"""Exact display and conditional mean-pair/angle scope tests."""

import os
import unittest
from pathlib import Path

from benchmarks import xiang_mean_pair_scope as m


class XiangMeanPairScopeTest(unittest.TestCase):
    def test_equivalent_mean_pair(self):
        r=m.mean_pair()
        self.assertLess(r["equivalent_timing_interval_us"][1],100)
        self.assertGreater(r["equivalent_timing_interval_us"][0],0)
        self.assertEqual(r["cycles"],20.)
        self.assertLess(r["gain_interval"][0],r["gain_ratio"])
        self.assertGreater(r["gain_interval"][1],r["gain_ratio"])

    def test_cross_axis(self):
        for angle in (0.,.3):
            for beta,gamma in ((1,0),(1,1),(0,0),(-1,0),(0,1)):
                r=m.conditional_case(angle,beta,gamma)
                self.assertLess(r["native_endpoint_error_A"],1e-8)
                if beta==1 or gamma==1:
                    self.assertAlmostEqual(r["inferred_R_ohm"],2.)
                    self.assertAlmostEqual(r["inferred_L_mH"],1.2)
                else:
                    self.assertGreater(r["inferred_R_ohm"],2.)
                    self.assertLess(r["inferred_L_mH"],1.2)
        with self.assertRaises(ValueError):
            m.conditional_case(0.,2,0)

    def test_wrong_source(self):
        with self.assertRaises(ValueError):
            m.source(Path(__file__))

    @unittest.skipUnless(os.getenv("OEAL_XIANG_MEAN_PDF"),"exact PDF required")
    def test_actual_vector(self):
        try:
            import fitz  # noqa: F401
        except ImportError:
            self.skipTest("optional exact vector decoder unavailable")
        r=m.run(os.environ["OEAL_XIANG_MEAN_PDF"])
        self.assertEqual(len(r["display"]),6)
        self.assertTrue(all(x["coverage"]>.9999999 for x in r["display"]))
        self.assertEqual([x["guards"]["0.5"]["printed_overlap"] for x in r["display"]],
                         [None,None,True,True,False,False])
        self.assertEqual([x["guards"]["1.0"]["printed_overlap"] for x in r["display"]],
                         [None,None,True,True,True,True])
        self.assertFalse(r["original_numerical_acceptance"])
        self.assertFalse(r["hardware_acceptance"])

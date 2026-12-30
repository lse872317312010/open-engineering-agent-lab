import importlib.util
import os
import unittest
from pathlib import Path

from benchmarks import frontier_ortatepe_srls as s


class SRLSTest(unittest.TestCase):
    def test_wrong_source(self):
        with self.assertRaisesRegex(ValueError,"exact unlinked"):
            s.source(Path(__file__))

    @unittest.skipUnless(importlib.util.find_spec("numpy"),"rank audit requires NumPy")
    def test_math_witness(self):
        r=s.algebra(s.model())
        self.assertEqual(r["d_zero_rank"],0)
        self.assertEqual(r["q_dynamic_rank"],2)
        self.assertAlmostEqual(r["q_derivative_witness_v"],.27)
        self.assertGreater(r["d_zero_covariance_after_2000"],20)
        self.assertLess(r["voltage_headroom"][-1]["margin_v"],-5)

    @unittest.skipUnless(importlib.util.find_spec("numpy"),"native PMSM requires NumPy")
    def test_native_branches(self):
        r=s.native(s.model())
        self.assertEqual(r["native_holds"],12000)
        self.assertEqual(r["native_substeps"],48000)
        self.assertEqual(r["rejected_conditions"][0]["rpm"],1000)
        rows=[c for x in r["traces"] for c in x["cases"]]
        self.assertEqual(len(rows),54)
        for x in rows:
            self.assertLess(x["independent_batch_relative_max"],1e-9)
            self.assertEqual(x["joint_rank"],4)
            if x["branch"]!="oracle_nuisance":
                self.assertIsNotNone(x["rejected_at"])
        self.assertTrue(all(x["joint_max_relative_error"]<1e-10 for x in rows
                            if x["mode"]=="oracle_same_epoch"))
        a=next(t for t in r["traces"] if t["rpm"]==500 and t["d_target_amplitude_a"]==.5)
        b={ (c["mode"],c["branch"]):c for c in a["cases"] }
        self.assertLess(b["filtered_interval_aligned","oracle_nuisance"]
                        ["joint_max_relative_error"],.001)
        self.assertGreater(b["filtered_backward","oracle_nuisance"]
                           ["joint_max_relative_error"],.8)
        self.assertLess(b["oracle_same_epoch","oracle_nuisance"]["max_terminal_relative_error"],.001)

    @unittest.skipUnless(importlib.util.find_spec("numpy"),"RLS requires NumPy")
    def test_nonpositive_covariance_denominator(self):
        import numpy as np
        with self.assertRaisesRegex(ValueError,"nonpositive"):
            s.update(np,np.zeros(2),-np.eye(2),np.ones(2),1.)

    @unittest.skipUnless(os.environ.get("OEAL_ORTATEPE_SRLS_PDF"),
                         "operator-local exact PDF required")
    def test_source(self):
        r=s.source(os.environ["OEAL_ORTATEPE_SRLS_PDF"])
        self.assertEqual(r["table3_timing_us_percent"],[[25.2,50.4],[14.4,28.8]])
        self.assertEqual(r["abstract_timing_us_percent"],[26.5,53.])
        self.assertEqual(r["table5_alpha"],.9)
        self.assertEqual(r["table5_lambda"],.995)
        self.assertAlmostEqual(r["effective_memory_ms"],10.)
        self.assertAlmostEqual(r["recomputed_relative_percent"][0],2.5974025974)


if __name__=="__main__":
    unittest.main()

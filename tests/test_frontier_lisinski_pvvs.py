import importlib.util
import math
import os
import unittest
from pathlib import Path

from benchmarks import frontier_lisinski_pvvs as p


class PVVSTest(unittest.TestCase):
    def test_wrong_source(self):
        with self.assertRaisesRegex(ValueError,"exact unlinked"):
            p.source(Path(__file__))

    def test_math_counterexamples(self):
        r=p.algebra(p.model())
        self.assertAlmostEqual(r["zeta"],161.29)
        self.assertAlmostEqual(r["unclipped_two_axis_voltage_v"],math.sqrt(2)*100)
        self.assertAlmostEqual(r["clipped_two_axis_voltage_v"],100)
        x=r["zero_error_rows"]
        self.assertEqual(x[0]["correct_delta_iq_a"],0)
        self.assertLess(x[0]["literal_rhoq_a"],0)
        self.assertEqual(x[2]["zero_error_candidate_max_v"],0)
        self.assertAlmostEqual(x[2]["required_zero_current_voltage_v"],76.32)
        self.assertGreater(x[3]["native_exact_zero_hold_iq_a"],0)
        self.assertLess(x[2]["native_exact_zero_hold_iq_a"],-.59)

    def test_domain(self):
        m=p.model()
        with self.assertRaises(ValueError):
            p.candidates(m,0j,0.,0.)
        with self.assertRaises(ValueError):
            p.clip(complex(math.inf,0.))
        with self.assertRaises(ValueError):
            p.choose(m,0j,0j,0.,1.,p.L,"bad",p.L)
        v=p.candidates(m,3+4j,-2.,p.L)
        self.assertEqual(len(v),4)
        self.assertTrue(all(abs(x)<=p.KPP+1e-12 for x in v))

    @unittest.skipUnless(importlib.util.find_spec("numpy"),"native PMSM requires NumPy")
    def test_native(self):
        r=p.native(p.model())
        self.assertEqual(r["holds"],9600)
        self.assertEqual(r["substeps"],38400)
        self.assertEqual(len(r["rows"]),24)
        self.assertTrue(all(x["independent_exact_max_a"]<6e-11 for x in r["rows"]))
        self.assertTrue(all(x["compiler_reference_max"]<1e-12 for x in r["rows"]))
        nominal=next(x for x in r["rows"] if x["speed_rad_s"]==100
                     and x["controller_l_ratio"]==1. and x["epoch"]=="predicted_k1")
        self.assertGreater(nominal["terminal_q_bias_a"],.6)
        self.assertLess(nominal["terminal_iq_pp_a"],1e-10)
        mismatch=[x for x in r["rows"] if x["speed_rad_s"]==0
                  and x["controller_l_ratio"]==1.5 and x["scale_l_ratio"]==1.5]
        self.assertGreater(mismatch[0]["terminal_iq_pp_a"],1.)
        self.assertLess(mismatch[1]["terminal_iq_pp_a"],1e-10)
        frozen=[x for x in r["rows"] if x["controller_l_ratio"]==1.5
                and x["scale_l_ratio"]==1.]
        self.assertEqual(len(frozen),8)

    @unittest.skipUnless(os.environ.get("OEAL_LISINSKI_PVVS_PDF"),
                         "operator-local exact source PDF required")
    def test_source(self):
        s=p.source(os.environ["OEAL_LISINSKI_PVVS_PDF"])
        self.assertEqual(s["table5_timing_us"][1],[30.02,26.91,31.26])
        self.assertEqual(s["table3_nominal"][4][-1],.23)
        self.assertEqual(s["table4_inductance_plus50"][4][-1],.23)
        self.assertEqual(s["source_worst_runtime_period_percent"],31.26)
        self.assertEqual(s["controller_sampling_hz"],10000)
        self.assertEqual(s["scope_sampling_hz"],800000)


if __name__=="__main__":
    unittest.main()

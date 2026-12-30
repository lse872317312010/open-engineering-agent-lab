import math
import os
import tempfile
import unittest
from pathlib import Path

import numpy as np

from benchmarks import chen_dclink_deadtime as bench


class ChenDclinkTests(unittest.TestCase):
    def test_source_equations_and_ambiguity(self):
        model=bench.compiled_equations()
        current, loss=bench.eq_eval(model,np.array([3.,-1.,-2.]),[.8,.5,.2],
                                   np.array([1.,-1.,-1.]),3e-6)
        self.assertAlmostEqual(current,1.5)
        self.assertAlmostEqual(loss[0],12.2)
        self.assertAlmostEqual(loss[1],0.)
        table=bench.table_audit()
        self.assertEqual(sum(not r["printed_nonnegative"] for r in table["table2"]),5)
        self.assertEqual([r["alternate_matching_table_code"] for r in table["table2"]],
                         [[3],[1],[5],[4],[6],[2]])
        self.assertEqual(table["table4_mismatch_count"],26)
        self.assertAlmostEqual(table["eq13_power_vs_eq14_amplitude_scale_ratio"],math.sqrt(1.5))

    def test_pulse_guard_voltage_and_native_charge(self):
        model=bench.compiled_equations()
        with self.assertRaisesRegex(ValueError,"pulse infeasible"):
            bench.switching_events([.001,.5,.5],np.array([1.,-1.,-1.]),3e-6)
        self.assertEqual(bench.native_aperture(model,1800,80,-46.7,3e-6,.1,
                         "source_precomp_reference")["status"],"conditional_linear_voltage_exceeded")
        r=bench.native_aperture(model,500,80,-46.7,3e-6,.1,"source_precomp_reference",True)
        self.assertEqual(r["status"],"complete")
        self.assertLess(r["independent_augmented_charge_error_a"],1e-4)
        self.assertLess(r["independent_augmented_state_error"],1e-6)
        self.assertLess(abs(r["precomp_reference_mid_error_a"]),.01)
        self.assertGreater(abs(r["wrong_compensated_port_mid_error_a"]),1)

    def test_wrong_pdf_link(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"bad.pdf"
            p.write_bytes(b"wrong")
            with self.assertRaisesRegex(ValueError,"identity"):
                bench.checked_pdf(p)
            link=Path(d)/"link.pdf"
            link.symlink_to(p)
            with self.assertRaisesRegex(ValueError,"identity"):
                bench.checked_pdf(link)

    @unittest.skipUnless(os.getenv("OEAL_CHEN_SOURCE_PDF"),"authorized source unavailable")
    def test_full_actual_source_native(self):
        x=bench.run(os.environ["OEAL_CHEN_SOURCE_PDF"])
        self.assertFalse(x["hardware_acceptance"])
        self.assertFalse(x["source_dc_voltage_known"])
        self.assertFalse(x["original_numerical_reproduction"])
        self.assertEqual(len(x["source_audit"]["page_control_glyph_locations"]),4)
        cases=x["native_cases"]
        self.assertEqual(len(cases),33)
        self.assertEqual(sum(len(c["trials"]) for c in cases),1188)
        self.assertEqual(sum(c["complete"] for c in cases),972)
        self.assertEqual(sum(c["fixed_sign_valid"] for c in cases),846)
        self.assertEqual(sum(c["crossing_nodes"] for c in cases),126)
        refs=[r for c in cases for r in c["trials"]
              if r.get("independent_augmented_charge_error_a") is not None]
        self.assertEqual(len(refs),81)
        self.assertLess(max(r["independent_augmented_charge_error_a"] for r in refs),1e-6)


if __name__=="__main__":
    unittest.main()

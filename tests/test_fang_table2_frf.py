"""Fang Eq14, native FRF and exact source/output guards."""
import os
import tempfile
import unittest
from pathlib import Path

from benchmarks import fang_table2_frf as f

PDF = os.getenv("OEAL_FANG_FRF_PDF")


class FangFRF(unittest.TestCase):
    def test_independent_eq14(self):
        for b1,b2,*_ in f.GAINS.values():
            for w in (0.,500.,1000.):
                for ratio in (.5,2.):
                    num,den=f.coefficients(w,ratio,b1,b2)
                    q=f.ideal_check(w,ratio,b1,b2,num,den)
                    self.assertLess(q["complex_gain_error"],1e-8)
                    self.assertLess(q["characteristic_coefficient_error"],1e-10)
                    p=f.algebraic_peak(num,den)
                    self.assertGreater(p["selected_roots"],0)

    def test_native(self):
        b1,b2,*_=f.GAINS["P1"]
        nominal=f.native(500.,.5,b1,b2,16)
        wrong=f.native(500.,.5,b1,b2,16,wrong=True)
        low=f.native(500.,.5,b1,b2,16,bus=.5)
        self.assertEqual(nominal["status"],"complete")
        self.assertEqual(nominal["holds"],f.N)
        self.assertEqual(wrong["status"],"complete")
        self.assertGreater(wrong["wrong_epoch_held_voltage_delta_V"],0)
        self.assertEqual(low["status"],"voltage_guard")
        self.assertEqual(low["holds"],0)
        unstable=f.native(1000.,8.,b1,b2,16)
        self.assertEqual(unstable["status"],"unstable_linear_guard")
        self.assertEqual(unstable["holds"],0)

    def test_wrong_source_and_output(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"wrong.pdf"
            p.write_bytes(b"%PDF-1.4\nwrong")
            with self.assertRaises(ValueError):
                f.source(p)
            with self.assertRaises(ValueError):
                f.atom.checked_output(p,p.parent,False)

    @unittest.skipUnless(PDF,"exact publisher PDF operator-local")
    def test_exact_source(self):
        f.source(PDF)


if __name__=="__main__":
    unittest.main()

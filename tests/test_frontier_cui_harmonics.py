import importlib.util
import os
import tempfile
import unittest
from pathlib import Path

from benchmarks import frontier_cui_harmonics as c


class CuiTests(unittest.TestCase):
    def test_source_free_windows(self):
        r=c.run()
        self.assertEqual(len(r["window_cases"]),20)
        self.assertEqual(r["compiler_window_probes"],40)
        self.assertFalse(r["source_adc_period_verified"])
        self.assertFalse(r["full_publication_acceptance"])
        self.assertFalse(r["hardware_acceptance"])
        self.assertLess(r["alias_100Nm_140Hz_at_1Hz_max_Nm"],1e-8)
        for case in r["window_cases"]:
            self.assertLess(max(x["independent_A"] for x in case["cases"]),1e-10)
            self.assertLess(max(x["voltage_error_V"] for x in case["cases"]),1e-13)
        a=r["window_cases"]
        self.assertLess(a[0]["cases"][0]["error_A"],.002)
        self.assertGreater(a[1]["cases"][0]["error_A"],.05)
        self.assertGreater(a[3]["cases"][0]["error_A"],2.5)
        self.assertGreater(a[4]["cases"][0]["error_A"],4.9)
        self.assertGreater(a[5]["cases"][0]["error_A"],.3)
        self.assertLess(a[-2]["cases"][0]["error_A"],.002)
        self.assertGreater(a[-1]["cases"][0]["error_A"],.4)

    def test_invalid_window(self):
        m=c.model()
        for rpm in (0.,-200.,float("nan"),.00001):
            with self.assertRaises(ValueError):
                c.average(m,rpm)
        with self.assertRaises(ValueError):
            c.average(m,200.,epoch=2)

    def test_wrong_source_predecoder(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"wrong.pdf"
            p.write_bytes(b"wrong")
            with self.assertRaisesRegex(ValueError,"wrong exact Cui"):
                c.source_display(p)

    @unittest.skipUnless(importlib.util.find_spec("numpy"),"optional native numpy")
    def test_native(self):
        r=c.native(c.model())
        self.assertEqual(sum(x["substeps"] for x in r),14400)
        self.assertLess(max(x["max_independent_A"] for x in r),1e-7)
        self.assertLess(r[0]["current_target_rms_A"],.004)
        self.assertGreater(r[1]["current_target_rms_A"],6.)
        self.assertGreater(r[2]["current_target_rms_A"],3.)
        self.assertGreater(r[3]["current_target_rms_A"],.4)

    @unittest.skipUnless(os.getenv("OEAL_CUI_PDF") and importlib.util.find_spec("fitz")
                         and importlib.util.find_spec("numpy"),"exact operator-local PDF")
    def test_exact_display(self):
        r=c.source_display(Path(os.environ["OEAL_CUI_PDF"]))
        self.assertEqual(len(r["fft_bars"]),6)
        self.assertEqual(len(r["membership"]),3)
        for a in r["membership"][1:]:
            lo,hi=a["display"]
            self.assertLess(hi,1.)
            self.assertGreater(a["positive_printed_conditional"],1.)
            self.assertLessEqual(lo,a["bounded_bell_conditional"])
            self.assertGreaterEqual(hi,a["bounded_bell_conditional"])
        self.assertLess(r["fft_bars"][2]["ratio_display"][1],.115)
        self.assertGreater(r["fft_bars"][2]["center_hz_display"][0],
                           r["fft_bars"][2]["nominal_hz"])
        self.assertGreater(r["after_extrema"][0]["display_min"][0],960.)
        self.assertLess(r["after_extrema"][0]["reported_min"],955.)
        self.assertLess(r["sixth_order_alias_hz"],1e-10)

"""Huo source-conditioned Eq3/5 and exact raster aperture checks."""

import importlib.util
import os
import tempfile
import unittest
from pathlib import Path

from benchmarks import huo_source_sim_bode as h


class HuoSourceSimBodeTests(unittest.TestCase):
    def test_eq3_phase_and_magnitude_distinction(self):
        r=h.math_audit()
        a,b,*rest=r["conditional_eq3_responses"]
        self.assertAlmostEqual(a["phase45_hz"],582.5475230950034)
        self.assertAlmostEqual(b["phase45_hz"],776.730030793338)
        self.assertEqual([x["phase45_hz"] for x in rest],list(h.BANDS))
        self.assertTrue(all(x["phase45_hz"]<x["magnitude3dB_hz"]
                            and x["native_reference_error"]<1e-10
                            for x in r["conditional_eq3_responses"]))
        self.assertEqual(r["native_frequency_evaluations"],35)

    def test_source_guard(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"source.pdf"
            with self.assertRaises(ValueError):
                h.source(p)
            with p.open("wb") as f:
                f.truncate(h.PDF_BYTES)
            with self.assertRaisesRegex(ValueError,"PDF bytes"):
                h.source(p)
            link=Path(d)/"link.pdf"
            link.symlink_to(p)
            with self.assertRaises(ValueError):
                h.source(link)

    @unittest.skipUnless(os.getenv("OEAL_HUO_SIM_BODE_PDF"),"operator-local exact PDF absent")
    def test_source_identity(self):
        self.assertEqual(h.sha(h.source(os.environ["OEAL_HUO_SIM_BODE_PDF"])),h.PDF_SHA)

    @unittest.skipUnless(os.getenv("OEAL_HUO_SIM_BODE_PDF") and importlib.util.find_spec("fitz"),
                         "operator-local exact PDF or optional raster dependency absent")
    def test_exact_display_aperture(self):
        r=h.audit(os.environ["OEAL_HUO_SIM_BODE_PDF"])
        a=r["source_bandwidth_labels"]
        self.assertEqual([v["source_display_phase_contains_minus45"] for v in a],[True]*3)
        self.assertEqual([v["source_display_gain_contains_minus3"] for v in a],[None,False,False])
        self.assertEqual(len(r["fig8_fig9_phase_cross_checks"]),6)
        self.assertFalse(any(v["fig8_interval_contains_fig9"] for v in
                             r["fig8_fig9_phase_cross_checks"]))
        self.assertEqual([v["definite_phase_recovery"] for v in
                          r["source_phase_recovery_cases"]],[False,True,False])
        self.assertFalse(r["author_Simulink_replay"])
        self.assertFalse(r["hardware_acceptance"])


if __name__=="__main__":
    unittest.main()

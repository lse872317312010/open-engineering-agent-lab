import importlib.util
import math
import os
import tempfile
import unittest
from pathlib import Path

from benchmarks import classic_jansen_fig8_loading as m
from benchmarks.classic_paper_components import jansen_hfi_features, load

SOURCE = os.environ.get("OEAL_JANSEN_PDF")
HAS_FITZ = importlib.util.find_spec("fitz") is not None


class JansenLoadingTest(unittest.TestCase):
    def test_phase_ambiguity_and_guard(self):
        report = m.evaluate_case([1.7, 1.8], [1.9, 2.0], load("jansen"))
        self.assertAlmostEqual(
            report["scalar_center_ratio"], report["ideal_normalization_ratio"], places=12
        )
        same = report["same_phase_witness"]
        other = report["different_phase_witness"]
        for a, b in zip(
            same["impedance_magnitudes_ohm"], other["impedance_magnitudes_ohm"], strict=True
        ):
            self.assertAlmostEqual(a, b, places=12)
        self.assertGreater(other["ratio_magnitude"], same["ratio_magnitude"] * 4)
        self.assertGreater(other["ratio_phase_deg"], 50)
        with self.assertRaises(ValueError):
            jansen_hfi_features(1.0, 0.001, 0.002, 60.0, 0.0, 0.0, 0.0, 0.0, 0)
        with self.assertRaises(ValueError):
            m.complex_ratio(1.0, 2.0, 0.0, math.pi)
        with self.assertRaises(ValueError):
            m.impedance_ratio_box([0.0, 1.0], [2.0, 3.0])

    @unittest.skipUnless(SOURCE and HAS_FITZ, "exact source and optional PyMuPDF required")
    def test_exact_display(self):
        r = m.build(SOURCE)
        self.assertEqual(len(r["cases"]), 4)
        self.assertLess(r["contrasts"]["mod1"]["heavy_over_light_interval"][1], 0.31)
        self.assertFalse(r["contrasts"]["mod1"]["intervals_overlap"])
        self.assertTrue(r["contrasts"]["mod2"]["intervals_overlap"])
        self.assertGreater(r["contrasts"]["mod2"]["heavy_over_light_interval"][1], 1)
        self.assertFalse(r["scientific_acceptance"])
        self.assertFalse(r["hardware_acceptance"])
        self.assertEqual(r, m.build(SOURCE))

    @unittest.skipUnless(SOURCE and HAS_FITZ, "exact source and optional PyMuPDF required")
    def test_source_tamper(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "bad.pdf"
            b = bytearray(Path(SOURCE).read_bytes())
            b[len(b) // 2] ^= 1
            p.write_bytes(b)
            with self.assertRaises(ValueError):
                m.load_raster(p)
            p.unlink()
            p.symlink_to(Path(SOURCE).absolute())
            with self.assertRaises(ValueError):
                m.load_raster(p)

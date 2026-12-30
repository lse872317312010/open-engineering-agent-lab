import importlib.util
import os
import tempfile
import unittest
from pathlib import Path

from benchmarks import classic_liu_fig10_cooling as m

SOURCE = os.environ.get("OEAL_LIU_PDF")
HAS_FITZ = importlib.util.find_spec("fitz") is not None


class LiuCoolingTest(unittest.TestCase):
    def test_rounding_baseline_and_native_counterexample(self):
        r = m.summarize(m.rounding(*m.LABELS["R_ohm"]))
        psi = m.summarize(m.rounding(*m.LABELS["psi_mWb"]))
        self.assertFalse(
            m.overlap(r["normalized_cooling_fraction"], psi["normalized_cooling_fraction"])
        )
        self.assertIsNone(m.summarize(m.rounding(*m.LABELS["Ld_mH"]))["apparent_tau_min"])
        self.assertIsNone(m.fractions([[0.0, 1.0], [0.5, 1.5], [0.2, 0.4]]))
        p = m.apparent_response(m.LABELS)
        self.assertLess(p["independent_analytic_error"], 1e-10)
        self.assertLess(p["native_free_asymptote_error_max"], 1e-10)
        self.assertGreater(abs(p["common_fixed_baseline_residual"][0]), 0.005)
        self.assertGreater(abs(p["common_fixed_baseline_residual"][1]), 0.1)
        with self.assertRaises(ValueError):
            m.apparent_response(m.LABELS, 0.0)

    @unittest.skipUnless(SOURCE and HAS_FITZ, "exact local PDF and optional PyMuPDF required")
    def test_exact_source_geometry(self):
        r = m.build(SOURCE)
        self.assertEqual(
            r["common_factor_interval_overlap"],
            dict(marker_geometry=True, data_tip_rounding=False, prose_rounding=False),
        )
        self.assertEqual(r["source_condition_minutes"], [0, 20, 29])
        self.assertGreater(r["marker_geometry"]["Ld_mH"]["normalized_cooling_fraction"][0], 1.0)
        self.assertFalse(r["scientific_acceptance"])
        self.assertFalse(r["hardware_acceptance"])
        self.assertEqual(r, m.build(SOURCE))

    @unittest.skipUnless(SOURCE and HAS_FITZ, "exact local PDF and optional PyMuPDF required")
    def test_source_mutation_and_alias(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "source.pdf"
            b = bytearray(Path(SOURCE).read_bytes())
            b[len(b) // 2] ^= 1
            p.write_bytes(b)
            with self.assertRaises(ValueError):
                m.source_geometry(p)
            p.unlink()
            p.symlink_to(Path(SOURCE).absolute())
            with self.assertRaises(ValueError):
                m.source_geometry(p)

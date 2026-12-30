import importlib.util
import math
import os
import tempfile
import unittest
from pathlib import Path

from benchmarks.classic_zmood_fig12_detune import W0, analytic_detuning, load_plot, response, run

PDF = os.environ.get("OEAL_ZMOOD_PDF")
HAS_FITZ = importlib.util.find_spec("fitz") is not None


class ZmoodFig12Test(unittest.TestCase):
    def test_exact_normalization_and_singularity(self):
        rows = analytic_detuning()
        self.assertIsNone(rows[0]["fixed_k_peak_linear"])
        self.assertLess(rows[0]["fixed_k_detune_48_db"], -20.0)
        self.assertAlmostEqual(rows[-1]["relative_half_power_width_hz"], 8.0)
        self.assertLess(rows[-1]["fixed_k_detune_48_db"], rows[1]["fixed_k_detune_48_db"])
        self.assertGreater(rows[-1]["fixed_ki_1_detune_48_db"], rows[1]["fixed_ki_1_detune_48_db"])
        with self.assertRaisesRegex(ValueError, "singular"):
            response(W0, 0.0)
        for w, wc, g in ((float("nan"), 1.0, 1.0), (W0, -1.0, 1.0), (W0, 1.0, float("inf"))):
            with self.assertRaises(ValueError):
                response(w, wc, gain=g)
        self.assertAlmostEqual(abs(response(W0, math.pi / 2, gain=math.pi / 2)), 1.0)

    @unittest.skipUnless(PDF and HAS_FITZ, "exact original source and optional renderer required")
    def test_source_frozen_features_and_wrong_hypotheses(self):
        r = run(Path(PDF))
        self.assertFalse(r["scientific_acceptance"])
        self.assertFalse(r["hardware_acceptance"])
        self.assertEqual(r["wide_feature_count"], 12)
        self.assertEqual(
            r["wide_branch_overlap_counts"],
            dict(printed_eq12=12, double_numerator=8, half_denominator_damping=1),
        )
        self.assertEqual(len(r["features"]), 16)
        self.assertTrue(all(f["branches"]["printed_eq12"]["overlaps"] for f in r["features"]))
        self.assertLess(
            max(
                v["independent_state_max_error"]
                for f in r["features"]
                for v in f["branches"].values()
            ),
            1e-9,
        )

    @unittest.skipUnless(PDF and HAS_FITZ, "exact original source and optional renderer required")
    def test_same_size_pdf_tamper_and_alias(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "source.pdf"
            raw = bytearray(Path(PDF).read_bytes())
            raw[len(raw) // 2] ^= 1
            p.write_bytes(raw)
            with self.assertRaisesRegex(ValueError, "PDF identity differs"):
                load_plot(p)
            p.unlink()
            p.symlink_to(Path(PDF))
            with self.assertRaisesRegex(ValueError, "unlinked"):
                load_plot(p)

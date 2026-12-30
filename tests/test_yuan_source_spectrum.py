"""Yuan original-source spectrum boundaries and no-clobber output."""

import importlib.util
import os
import tempfile
import unittest
from pathlib import Path

from benchmarks import yuan_source_spectrum as p


class YuanSpectrumTests(unittest.TestCase):
    def test_display_grid(self):
        self.assertEqual(len(p.FREQS), 84)
        self.assertEqual(p.FREQS[-1], 996)
        self.assertTrue(set(p.SELECT) <= set(p.FREQS))
        self.assertEqual(len(p.CAL), 4)
        self.assertEqual(len({v[1] - v[2] for v in p.CAL}), 4)

    def test_no_clobber(self):
        with tempfile.TemporaryDirectory() as d:
            q = Path(d).resolve() / "result.json"
            p.publish(q, b"original", False)
            p.publish(q, b"original", True)
            with self.assertRaises(ValueError):
                p.publish(q, b"new", False)
            with self.assertRaises(ValueError):
                p.publish(q, b"new", True)
            self.assertEqual(q.read_bytes(), b"original")
            link = q.with_name("linked")
            link.symlink_to(q)
            with self.assertRaises(ValueError):
                p.publish(link, b"new", False)

    @unittest.skipUnless(os.getenv("OEAL_YUAN_PDF"), "authorized source absent")
    def test_source_identity_tamper(self):
        q = Path(os.environ["OEAL_YUAN_PDF"])
        raw = p.source(q)
        with self.assertRaises(ValueError):
            p.publish(q, b"new", False)
        with tempfile.TemporaryDirectory() as d:
            bad = Path(d).resolve() / "bad.pdf"
            bad.write_bytes(raw[:-1] + bytes([raw[-1] ^ 1]))
            with self.assertRaises(ValueError):
                p.source(bad)
            bad.unlink()
            bad.symlink_to(q.absolute())
            with self.assertRaises(ValueError):
                p.source(bad)

    @unittest.skipUnless(os.getenv("OEAL_YUAN_PDF"), "authorized source absent")
    @unittest.skipUnless(importlib.util.find_spec("fitz"), "optional PyMuPDF absent")
    def test_actual_source_normalized_spectrum(self):
        r = p.audit(os.environ["OEAL_YUAN_PDF"])
        self.assertEqual(len(r["selected_source_display_bins"]), 36)
        self.assertEqual(
            [x["fully_supported_bins"] for x in r["source_display_summaries"]], [62, 70, 63, 71]
        )
        self.assertTrue(
            all(x["dominant_resolved_bin_hz"] == 72 for x in r["source_display_summaries"])
        )
        self.assertTrue(
            all(
                x["dominant_relative_percent_interval"][1] < 80
                for x in r["dominant_display_ratios"]
            )
        )
        for v in r["source_normalized_bin_comparisons"]:
            c = v["display_comparison_counts"]
            self.assertGreater(c["higher"], 0)
            self.assertGreater(c["lower"], c["higher"])
            self.assertEqual(sum(c.values()), 16 if v["band"] == "low_below_200" else 67)
        for k in (
            "source_fft_window_known",
            "source_normalization_denominator_known",
            "source_absolute_spectrum_recovered",
            "source_THD_recovered",
            "full_paper_acceptance",
            "hardware_acceptance",
        ):
            self.assertFalse(r[k])
        self.assertEqual(r["source_raw_measurement_rows"], 0)

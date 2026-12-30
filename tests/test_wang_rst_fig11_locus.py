import importlib.util
import os
import tempfile
import unittest
from pathlib import Path

import numpy as np

from benchmarks import wang_rst_fig11_locus as m

SOURCE = os.environ.get("OEAL_WANG_RST_PDF")
HAS_FITZ = importlib.util.find_spec("fitz") is not None


class WangLocusTest(unittest.TestCase):
    def test_nominal_independent_recurrence_and_negative(self):
        for design in (1, 2):
            for f in (50, 200, 800):
                rr, eig, err, _ = m.denominator(design, f, 0.0, 0.0, m.BRANCHES[0])
                self.assertLess(err, 1e-11)
                self.assertAlmostEqual(max(abs(rr)), max(abs(eig)), places=11)
        actual = m.sweep(2, m.BRANCHES[0])
        est = m.sweep(2, m.BRANCHES[1])
        self.assertEqual(actual["unstable_or_boundary_cases"], 15)
        self.assertEqual(est["unstable_or_boundary_cases"], 0)
        self.assertGreater(actual["worst"]["radius"], 1.04)
        self.assertGreater(actual["unstable_free_response_100_ticks"]["magnitude"], 100.0)
        self.assertLess(actual["unstable_free_response_100_ticks"]["relative_error"], 1e-10)
        self.assertLess(est["worst"]["radius"], 1.0)
        with self.assertRaises(ValueError):
            m.denominator(2, 850, 0.0, 0.0, m.BRANCHES[0])
        with self.assertRaises(ValueError):
            m.denominator(2, 200, 0.4, 0.5, m.BRANCHES[0])
        with self.assertRaises(ValueError):
            m.denominator(2, 200, 0.0, 0.0, "unknown")
        # Reducing the full polynomial to the repeated reference poles hides instability.
        _, _, _, den = m.denominator(2, 800, 0.0, 0.4, m.BRANCHES[0])
        self.assertGreater(max(abs(np.roots(den))), 1.0)
        self.assertLess(m.w.P, 1.0)

    @unittest.skipUnless(SOURCE and HAS_FITZ, "exact PDF and optional PyMuPDF required")
    def test_exact_source_zoom(self):
        report = m.build(SOURCE)
        self.assertEqual(sum(x["cases"] for x in report["cases"]), 1600)
        self.assertEqual([x["outer_inside_zoom"] for x in report["cases"]], [326, 350, 385, 400])
        self.assertEqual(
            [x["inside_zoom_and_display_cloud_rectangle"] for x in report["cases"]],
            [325, 325, 365, 384],
        )
        self.assertFalse(report["scientific_acceptance"])
        self.assertFalse(report["hardware_acceptance"])
        self.assertEqual(report, m.build(SOURCE))

    @unittest.skipUnless(SOURCE and HAS_FITZ, "exact PDF and optional PyMuPDF required")
    def test_source_mutation_alias(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "source.pdf"
            raw = bytearray(Path(SOURCE).read_bytes())
            raw[len(raw) // 2] ^= 1
            p.write_bytes(raw)
            with self.assertRaises(ValueError):
                m.source_boxes(p)
            p.unlink()
            p.symlink_to(Path(SOURCE).absolute())
            with self.assertRaises(ValueError):
                m.source_boxes(p)

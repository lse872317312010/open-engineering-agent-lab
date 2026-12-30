"""Exact source graphical bounds and source-free refusal checks."""

import os
import tempfile
import unittest
from pathlib import Path

import numpy as np

from benchmarks import wu_hrpwm_source_display as w

PDF = os.environ.get("OEAL_WU_HRPWM_DISPLAY_PDF")
PAGES = os.environ.get("OEAL_WU_HRPWM_DISPLAY_PAGES")


class WuDisplayGuards(unittest.TestCase):
    def test_source_and_geometry(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            p = root / "paper.pdf"
            p.write_bytes(b"%PDF-wrong")
            with self.assertRaisesRegex(ValueError, "identity"):
                w.source(p)
            with self.assertRaisesRegex(ValueError, "identity"):
                w.pixels(root, 11)
        for fn in (w.figure11, w.figure15):
            with self.assertRaisesRegex(ValueError, "guard"):
                fn(np.empty((0, 0, 3)), 1)
        with self.assertRaisesRegex(ValueError, "unresolved"):
            w.bands(np.zeros((4, 4), dtype=bool), (0, 4, 0, 4))


@unittest.skipUnless(PDF and PAGES, "operator-local exact Wu source and raster pages required")
class WuDisplayActual(unittest.TestCase):
    def test_exact_display(self):
        r = w.run(Path(PDF), Path(PAGES))
        self.assertEqual(r["intake"]["status"], "rejected")
        self.assertFalse(r["scientific_acceptance"])
        for branch in r["figure11"]:
            self.assertFalse(branch["jitter_independently_resolved"])
            a, b = branch["scope_cursor_deadtime_interval_ns"]
            self.assertLess(a, 4)
            self.assertGreater(b, 4)
            self.assertEqual(branch["period_from_counts_us"], 12.8)
            self.assertEqual(branch["printed_period_us"], 1.28)
            self.assertEqual(len(branch["rows"]), 2)
            for x in branch["rows"]:
                self.assertEqual(x["visible_edges"], 16)
                self.assertEqual(x["consecutive_gaps"], 15)
                self.assertTrue(x["all_adjacent_intervals_include_800"])
                a, b = x["mean_spacing_interval_ps"]
                self.assertLess(a, 800)
                self.assertGreater(b, 800)
        self.assertGreater(r["figure11"][0]["midpoint_gap_interval_ns"][0], 4)
        self.assertLess(r["figure11"][1]["midpoint_gap_interval_ns"][0], 4)
        for branch in r["figure15"]:
            self.assertAlmostEqual(branch["display_main_reduction_percent"], 50.4328, places=3)
            self.assertEqual([x["mode"] for x in branch["rows"]], ["CA-PWM", "CA-HRPWM"])
            for x in branch["rows"]:
                a, b = x["main"]["vertical_only_interval_ma"]
                self.assertLess(a, x["source_reported_max_ripple_ma"])
                self.assertGreater(b, x["source_reported_max_ripple_ma"])
                self.assertLess(x["zoom"]["detrended_span_ma"], x["main"]["detrended_span_ma"])
        self.assertLess(
            r["figure15"][0]["rows"][1]["zoom"]["fixed_fit_time_and_vertical_interval_ma"][1],
            r["figure15"][0]["rows"][0]["zoom"]["fixed_fit_time_and_vertical_interval_ma"][0],
        )

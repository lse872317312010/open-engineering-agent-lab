"""Exact source display diagnostics, no synthetic replacement."""

import os
import tempfile
import unittest
from pathlib import Path

import numpy as np

from benchmarks import zhao_hold_source_display as z

SOURCE = os.environ.get("OEAL_ZHAO_HOLD_SOURCE")


class ZhaoDisplayGuards(unittest.TestCase):
    def test_wrong_source_and_guard(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "source.pdf"
            p.write_bytes(b"%PDF-wrong")
            with self.assertRaisesRegex(ValueError, "identity"):
                z.source_intake(p)
            with self.assertRaisesRegex(ValueError, "identity"):
                z.pixels(Path(tmp), 20)
        for fn in (z.figure13, z.figure16):
            with self.assertRaisesRegex(ValueError, "guard"):
                fn(np.empty((0, 0, 3)), 0)
        with self.assertRaisesRegex(ValueError, "not resolved"):
            z.centers(np.zeros((3, 3), dtype=bool), 0, 3, 0, 3)


@unittest.skipUnless(SOURCE, "operator-local exact Zhao PDF and raster pages required")
class ZhaoDisplayActual(unittest.TestCase):
    def test_actual_source_and_recovery(self):
        p = Path(SOURCE)
        out = z.run(p / "source.pdf", p)
        self.assertEqual(out["intake"]["status"], "rejected")
        self.assertEqual(len(out["intake"]["control_glyphs"]), 20)
        self.assertFalse(out["scientific_acceptance"])
        self.assertEqual(len(out["figure13"]), 2)
        for branch in out["figure13"]:
            self.assertEqual([x["scheme"] for x in branch["rows"]], ["B", "RTLS", "E"])
            for x in branch["rows"]:
                self.assertTrue(x["summary_mean_outside_display"])
                a, b = x["visible_drop_interval_rpm"]
                self.assertLessEqual(a, x["summary_drop_mean_rpm"])
                self.assertGreaterEqual(b, x["summary_drop_mean_rpm"])
                self.assertEqual(x["visible_after_crossing_below_with_guard"], 0)
        self.assertEqual(len(out["figure16"]), 2)
        for x in out["figure16"]:
            self.assertFalse(x["delta_independently_resolved"])
            self.assertFalse(x["raw_health_sequence_available"])
            self.assertEqual(x["exact_equation30_hold_stored_register_changes_v"], 0)
            for field, value in (
                ("duration_interval_s", 0.16),
                ("hold_start_interval_s", 0.920),
                ("hold_end_interval_s", 1.080),
                ("measured_current_zero_interval_s", 0.934),
            ):
                a, b = x[field]
                self.assertLessEqual(a, value)
                self.assertGreaterEqual(b, value)
            self.assertAlmostEqual(x["visible_hold_voltage_center_v"], 0.6143, places=4)
            self.assertGreater(x["pixel_guard_v"], x["source_display_delta_v"])

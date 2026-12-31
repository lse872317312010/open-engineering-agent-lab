import importlib.util
import os
import tempfile
import unittest
from pathlib import Path

from benchmarks import yu_hao_calibration_display as m

SOURCE = os.getenv("OEAL_YU_HAO_DISPLAY_SOURCE")


class YuHaoCalibrationTest(unittest.TestCase):
    def test_axis_and_guards(self):
        self.assertEqual(m.calibrate(20, m.YAXES[13]), 4)
        self.assertEqual(m.calibrate(317, m.YAXES[13]), -1)
        self.assertEqual(m.calibrate(20, m.YAXES[15]), 20)
        self.assertEqual(m.calibrate(299, m.YAXES[15]), -5)
        lo, hi = m.peak_interval(198, 305, m.YAXES[13], 4)
        self.assertLess(lo, 1)
        self.assertGreater(hi, 1)
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "out.json"
            with self.assertRaises(ValueError):
                m.main([tmp, "--output", str(path)])
            self.assertFalse(path.exists())

    @unittest.skipUnless(SOURCE, "exact source image bytes")
    def test_source_hashes(self):
        self.assertEqual(set(m.pinned(SOURCE)), {13, 14, 15})

    @unittest.skipUnless(SOURCE and importlib.util.find_spec("PIL"), "exact PNGs and Pillow")
    def test_display_and_atomic(self):
        r = m.run(SOURCE)
        self.assertTrue(r["msi_visible_stroke_peak_interval_contains_printed_1"])
        self.assertTrue(r["mso_visible_stroke_peak_upper_below_printed_2"])
        self.assertTrue(r["mso_visible_stroke_peak_separated_from_baselines"])
        self.assertEqual(len(r["common_mso_display"]), 15)
        self.assertFalse(r["source_report_raw_residual_reproduced"])
        for x in r["common_mso_display"]:
            self.assertGreaterEqual(x["common_columns"], 934)
            self.assertLessEqual(x["common_columns"], 1050)
            self.assertGreater(
                x["independent_axis_corner_sensitivity"]["4"][
                    "spline_to_proposed_display_rms_ratio"
                ][0],
                4,
            )
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "out.json"
            m.main([SOURCE, "--output", str(path)])
            before = path.read_bytes()
            m.main([SOURCE, "--output", str(path), "--verify-only"])
            self.assertEqual(path.read_bytes(), before)
            with self.assertRaises(ValueError):
                m.main([SOURCE, "--output", str(path)])

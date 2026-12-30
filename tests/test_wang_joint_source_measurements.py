import importlib.util
import os
import shutil
import tempfile
import unittest
from pathlib import Path

import numpy as np

from benchmarks import wang_joint_source_measurements as w

SOURCE = os.environ.get("OEAL_WANG_JOINT_SOURCE_PDF")


class JointSourceTests(unittest.TestCase):
    def test_ratio_rounded_and_axis_direction(self):
        self.assertEqual(w.ratio_guard(25., 9., .5), [100*8.5/25.5, 100*9.5/24.5])
        self.assertTrue(w.table_audit()["50"][2]["summary_within_residual_guard"])
        self.assertFalse(w.table_audit()["50"][0]["summary_within_residual_guard"])
        lo, hi = w.interval(20, (10, 100), (30, 0), 1)
        self.assertLess(lo, 50)
        self.assertGreater(hi, 50)
        with self.assertRaises(ValueError):
            w.ratio_guard(0, 0, .5)

    def test_reject_empty_and_wrong_source(self):
        with self.assertRaisesRegex(ValueError, "insufficient"):
            w.visible_extrema(np.full((525, 1052), 255), w.ANGLES["14a"], True)
        with tempfile.TemporaryDirectory() as d:
            p = Path(d)/"source.pdf"
            p.write_bytes(b"wrong source")
            with self.assertRaisesRegex(ValueError, "identity"):
                w.source_images(p)

    @unittest.skipUnless(SOURCE and importlib.util.find_spec("PIL") and shutil.which("pdfimages"),
                         "local publisher source and raster tools required")
    def test_actual_source_and_replay(self):
        with tempfile.TemporaryDirectory() as d:
            out = Path(d)/"evidence"
            w.run(SOURCE, out)
            w.run(SOURCE, out, True)
            import json

            r = json.loads((out/"result.json").read_text())
            self.assertEqual(r["table3_speed_condition"]["table_adrc_mm_s"], 400)
            self.assertFalse(r["table3_speed_condition"]["adrc_display_plateau_has_400_mm_s"])
            self.assertFalse(r["table3_speed_condition"]["matched_source_condition_verified"])
            self.assertFalse(r["original_numerical_reproduction"])
            for fig in ("14", "17"):
                lo, hi = r["angle_half_span_comparison"][fig]["half_span_residual_percent_guard"]
                self.assertLess(hi, 52)
                self.assertGreater(lo, 30)
            p = out/"result.json"
            p.write_bytes(p.read_bytes()+b" ")
            with self.assertRaisesRegex(ValueError, "replay mismatch"):
                w.run(SOURCE, out, True)


if __name__ == "__main__":
    unittest.main()

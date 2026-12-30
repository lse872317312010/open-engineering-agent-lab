import importlib.util
import json
import os
import shutil
import tempfile
import unittest
from pathlib import Path

import numpy as np

from benchmarks import yuan_source_speed_ramp as y

SOURCE = os.environ.get("OEAL_YUAN_SOURCE_PDF")


class YuanSourceRampTests(unittest.TestCase):
    def test_reject_empty_and_wrong_source(self):
        with self.assertRaisesRegex(ValueError, "insufficient"):
            y.speed_aperture(np.zeros((2200, 1700, 3), dtype=np.int16), (920, 975), 120)
        with tempfile.TemporaryDirectory() as d:
            p = Path(d)/"source.pdf"
            p.write_bytes(b"wrong source")
            with self.assertRaisesRegex(ValueError, "identity"):
                y.source_image(p)

    def test_sample_resolution(self):
        self.assertTrue(all(x*1e-6 < y.native.T for row in y.TABLE_II_US for x in row))
        self.assertEqual(len(y.TABLE_II_US)*len(y.TABLE_II_US[0]), 16)

    @unittest.skipUnless(SOURCE and importlib.util.find_spec("PIL") and shutil.which("pdftoppm"),
                         "exact local reference and optional raster tools required")
    def test_actual_source_native_and_negative_branches(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)/"result"
            y.run(Path(SOURCE), root)
            result = json.loads((root/"result.json").read_text())
            self.assertEqual(result["native_linear_ramp_s"], .1535)
            cases = result["source_fig12_aperture"]
            self.assertEqual(cases["4"]["wider_2px_guards"], [None]*4)
            self.assertLess(cases["4"]["guarded_visible_peak_10_90_s"][0], .1)
            self.assertGreater(cases["4"]["guarded_visible_peak_10_90_s"][1], .1)
            self.assertEqual(result["table_ii_entries_below_one_control_sample"], 16)
            self.assertFalse(result["native_source_condition_verified"])
            self.assertEqual(sum(b["condition"]["ticks"] for b in
                                 result["native_engineering_branches"]), 5805)
            for branch in result["native_engineering_branches"]:
                self.assertEqual(branch["source_display_guard_intersection"],
                                 {"d": False, "q": False})
                self.assertLess(branch["global_independent_a"], 2e-6)
            with self.assertRaisesRegex(ValueError, "fresh output"):
                y.run(Path(SOURCE), root)


if __name__ == "__main__":
    unittest.main()

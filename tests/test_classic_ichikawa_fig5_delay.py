import json
import os
import shutil
import tempfile
import unittest
from pathlib import Path

from benchmarks.classic_ichikawa_fig5_delay import (
    local_native,
    run,
    write_fresh,
)

PDF = os.environ.get("OEAL_ICHIKAWA_FIG5_PDF")


class IchikawaFig5DelayTest(unittest.TestCase):
    def test_local_native(self):
        for speed in (500, 1000):
            for slope in (-250, 0, 250):
                for ticks in (0, 1, 50):
                    for scale in (1, 2):
                        angle, ea, ev = local_native(speed, slope, ticks, scale)
                        self.assertGreaterEqual(angle, 0)
                        self.assertLess(ea, 1e-9)
                        self.assertLess(ev, 1e-9)

    def test_output_and_source_refusal(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "fresh.json"
            write_fresh(p, {"test": 1})
            self.assertEqual(json.loads(p.read_text()), {"test": 1})
            with self.assertRaises(ValueError):
                write_fresh(p, {})
            with self.assertRaises(ValueError):
                run(p)
            alias = Path(tmp) / "alias"
            alias.symlink_to(p)
            with self.assertRaises(ValueError):
                write_fresh(alias, {})
            with self.assertRaises(ValueError):
                run(alias)

    @unittest.skipUnless(
        PDF and shutil.which("pdftoppm"), "exact source and optional raster required"
    )
    def test_actual_source(self):
        try:
            import PIL.Image  # noqa: F401
        except ImportError:
            self.skipTest("optional Pillow absent")
        r = run(Path(PDF).resolve())
        self.assertEqual(r["source_pole_pairs"], 2)
        self.assertEqual(r["source_sampling_period_s"], 0.0002)
        self.assertEqual(r["wrong_offset_speed_overlap_count"], 0)
        self.assertEqual(r["native_steps"], 3384)
        self.assertLess(r["native_independent_angle_error_deg"], 1e-9)
        self.assertAlmostEqual(
            r["nominal_common_delay_upper_s_with_constant_bias"], 0.00202886002886
        )
        self.assertEqual(
            [x["speed_error_rpm_pixel_extrema"] for x in r["rows"]],
            [[421, 439], [424, 442], [424, 437], [424, 437], [418, 434], [421, 439]],
        )
        for c in r["cases"]:
            self.assertTrue(all(x["speed_overlap"] for x in c["checks"]))
            self.assertEqual(c["common_bias_all_windows_deg"] is not None, c["delay_ticks"] <= 5)
            if c["delay_ticks"] == 10 and c["sign"] == 1:
                self.assertTrue(all(x["calibrated_angle_overlap"] for x in c["checks"][1:]))
        self.assertIsNone(r["source_delay_s"])
        self.assertFalse(r["scientific_acceptance"])
        self.assertFalse(r["hardware_acceptance"])

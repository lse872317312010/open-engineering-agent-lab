import json
import os
import tempfile
import unittest
from pathlib import Path

import numpy as np

from benchmarks import kahsay_source_fig12 as k


class KahsaySourceFig12Test(unittest.TestCase):
    def test_hash_preflight(self):
        with tempfile.TemporaryDirectory() as temp:
            p = Path(temp) / "source.pdf"
            p.write_bytes(b"bad")
            with self.assertRaisesRegex(ValueError, "identity"):
                k.read_images(p)
            p.write_bytes(b"x" * k.PDF_BYTES)
            with self.assertRaisesRegex(ValueError, "hash"):
                k.read_images(p)

    def test_censor_and_missing_crossing(self):
        image = np.full((676, 900, 3), 255, dtype=np.int16)
        image[551:555, 510:514] = (0, 255, 0)
        peak = k.torque_peak(image, "shaft_torque", "green", "reversal")
        self.assertTrue(peak["axis_bottom_touch_censored"])
        self.assertFalse(k.crossing(image, "motor_speed", "red", 0.1, (0.02, 0.65))["readable"])
        with self.assertRaisesRegex(ValueError, "no readable"):
            k.torque_peak(image, "shaft_torque", "red", "reversal")

    def test_same_panel_contrast(self):
        a = {"readable": True, "visible_pixel_x_bounds": [30, 32]}
        b = {"readable": True, "visible_pixel_x_bounds": [10, 12]}
        self.assertEqual(k.same_panel_delta(a, b, k.CAL["motor_speed"])["ordering"], "earlier")
        self.assertEqual(k.same_panel_delta(a, a, k.CAL["motor_speed"])["ordering"], "unresolved")
        self.assertFalse(
            k.same_panel_delta(a, {"readable": False}, k.CAL["motor_speed"])["readable"]
        )
        with self.assertRaises(ValueError):
            k.ratio([0, 1], [1, 2])

    @unittest.skipUnless(os.environ.get("OEAL_KAHSAY_FIG12_PDF"), "exact source absent")
    def test_actual_source_and_tamper(self):
        p = Path(os.environ["OEAL_KAHSAY_FIG12_PDF"])
        with tempfile.TemporaryDirectory() as temp:
            a, b = (Path(temp) / n for n in ("a", "b"))
            k.run(p, a)
            k.run(p, b)
            self.assertEqual((a / "result.json").read_bytes(), (b / "result.json").read_bytes())
            self.assertEqual((a / "receipt.json").read_bytes(), (b / "receipt.json").read_bytes())
            k.run(p, a, verify=True)
            r = json.loads((a / "result.json").read_text())
            self.assertEqual(len(r["cases"]), 4)
            self.assertTrue(
                r["cases"][3]["torques"]["shaft_torque"]["reversal"]["axis_bottom_touch_censored"]
            )
            self.assertGreater(
                r["cases"][3]["torques"]["motor_torque"]["visible_reversal_to_startup_abs_ratio"][
                    0
                ],
                1.0,
            )
            self.assertFalse(
                r["cases"][2]["display_speed_crossings"]["motor_speed"]["startup_0p1"]["readable"]
            )
            self.assertFalse(r["independent_hardware_validation"])
            (a / "result.json").write_text("{}")
            with self.assertRaisesRegex(ValueError, "replay mismatch"):
                k.run(p, a, verify=True)


if __name__ == "__main__":
    unittest.main()

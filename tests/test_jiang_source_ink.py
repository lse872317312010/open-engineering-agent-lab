import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np

from benchmarks import jiang_source_ink as j


class JiangSourceInkTest(unittest.TestCase):
    def test_source_preflight(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "source.pdf"
            p.write_bytes(b"bad source")
            with patch("builtins.__import__", side_effect=AssertionError("optional import")):
                with self.assertRaisesRegex(ValueError, "identity"):
                    j.read_images(p)
            p.write_bytes(b"x" * j.PDF_BYTES)
            with patch("builtins.__import__", side_effect=AssertionError("optional import")):
                with self.assertRaisesRegex(ValueError, "hash"):
                    j.read_images(p)

    def test_color_and_empty_reject(self):
        image = np.zeros((443, 710, 3), dtype=np.int16)
        with self.assertRaisesRegex(ValueError, "no source ink"):
            j.visible_bounds(image, "iq", "yellow", j.CAL["load"], (0.03, 0.09))
        image[200:204, 180:280] = (235, 162, 12)
        r = j.visible_bounds(image, "iq", "yellow", j.CAL["load"], (0.04, 0.08))
        self.assertTrue(r["visible_ink_envelope_a"][0] < r["visible_ink_envelope_a"][1])
        self.assertFalse(j.color_mask(image, "blue", 55).any())
        with self.assertRaises(ValueError):
            j.color_mask(image, "orange", 55)

    def test_native_torque_corners(self):
        r = j.torque_bounds((-2.0, 2.0), (10.0, 20.0))
        self.assertLess(r["native_independent_max_abs_nm"], 1e-10)
        self.assertTrue(r["simultaneity_not_known"])
        self.assertLess(r["conditional_corner_torque_nm"][0], 59.4)
        self.assertGreater(r["conditional_corner_torque_nm"][1], 118.8)

    @unittest.skipUnless(os.environ.get("OEAL_JIANG_SOURCE_PDF"), "exact local source absent")
    def test_actual_source_and_tamper(self):
        p = Path(os.environ["OEAL_JIANG_SOURCE_PDF"])
        with tempfile.TemporaryDirectory() as tmp:
            a, b = (Path(tmp) / n for n in ("a", "b"))
            j.run(p, a)
            j.run(p, b)
            self.assertEqual((a / "result.json").read_bytes(), (b / "result.json").read_bytes())
            self.assertEqual((a / "receipt.json").read_bytes(), (b / "receipt.json").read_bytes())
            j.run(p, a, verify=True)
            (a / "extra.txt").write_text("tamper")
            with self.assertRaisesRegex(ValueError, "receipt inventory"):
                j.run(p, a, verify=True)
            (a / "extra.txt").unlink()
            result = json.loads((a / "result.json").read_text())
            load = result["fig15"]["load_windows"][1]
            self.assertTrue(load["visible_measured_q_peak_exceeds_17_a"])
            self.assertFalse(load["visible_measured_q_peak_exceeds_17sqrt2_a"])
            self.assertFalse(result["original_numerical_reproduction"])
            self.assertFalse(result["independent_hardware_validation"])
            (a / "result.json").write_text("{}")
            with self.assertRaisesRegex(ValueError, "replay mismatch"):
                j.run(p, a, verify=True)


if __name__ == "__main__":
    unittest.main()

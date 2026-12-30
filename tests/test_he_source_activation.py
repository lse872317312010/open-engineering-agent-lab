"""Source-figure contract, plus optional actual publisher image replay."""

import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np

from benchmarks import he_source_activation as he


class TestHeSourceActivation(unittest.TestCase):
    def test_gap_sign_envelope(self):
        self.assertEqual(he.gap([1, 2], [4, 5]), [2, 4])
        self.assertEqual(he.gap([4, 5], [1, 2]), [-4, -2])

    def test_pure_dashed_reference_is_not_activation(self):
        im = np.full((110, 250, 3), 255, dtype=np.uint8)
        # Visual zero baseline and offline nominal dashes, no rising trace.
        im[99:102, 10:240] = [255, 0, 0]
        for x in range(10, 240, 12):
            im[35:38, x : x + 7] = [255, 0, 0]
        with self.assertRaisesRegex(ValueError, "plotted rise"):
            he.panel(im, 0, (10, 240), (100, 0, 1), 0.64, 0.67)

    def test_plotted_step_and_missing_baseline(self):
        im = np.full((110, 250, 3), 255, dtype=np.uint8)
        im[99:102, 10:80] = [255, 0, 0]
        im[33:101, 79:82] = [255, 0, 0]
        im[32:35, 80:240] = [255, 0, 0]
        r = he.panel(im, 0, (10, 240), (100, 0, 1), 0.64, 0.67)
        self.assertLess(r["activation_s"][0], 3.0435)
        self.assertGreater(r["activation_s"][1], 3.0435)
        self.assertEqual(r["zero_baseline_coverage"], 1.0)
        im[99:102, 10:77] = 255
        with self.assertRaisesRegex(ValueError, "zero baseline"):
            he.panel(im, 0, (10, 240), (100, 0, 1), 0.64, 0.67)

    def test_source_hash_rejects_replacement_before_decode(self):
        try:
            import PIL  # noqa: F401
        except ImportError:
            self.skipTest("Optional Pillow dependency")
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "fig011.jpg").write_bytes(b"wrong")
            with self.assertRaisesRegex(ValueError, "hash mismatch"):
                he.read_image(root, 11)

    def test_receipt_tamper(self):
        with (
            tempfile.TemporaryDirectory() as tmp,
            patch.object(he, "render", return_value={"result.json": b"{}", "receipt.json": b"{}"}),
        ):
            out = Path(tmp) / "result"
            he.run(tmp, out)
            he.run(tmp, out, True)
            (out / "result.json").write_bytes(b"wrong")
            with self.assertRaisesRegex(ValueError, "replay mismatch"):
                he.run(tmp, out, True)

    def test_exact_author_figures_if_available(self):
        root = os.getenv("OEAL_HE_FIGURE_ROOT")
        if not root:
            self.skipTest("Operator-supplied source images not configured")
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "result"
            r = he.run(root, out)
            self.assertEqual(len(r["panels"]), 24)
            self.assertTrue(all(lo > 0.8 for lo, hi in r["diagnostic"].values()))
            self.assertEqual(
                sum(
                    p["tail_8_to_9p8_s"]["agreement"].startswith("unresolved") for p in r["panels"]
                ),
                3,
            )
            self.assertFalse(r["adc_pwm_delay_verified"])
            self.assertFalse(r["scientific_acceptance"])
            self.assertEqual(he.run(root, out, True), r)


if __name__ == "__main__":
    unittest.main()

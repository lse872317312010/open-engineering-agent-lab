"""Source harmonic aperture algebra, raster negatives and optional exact-source replay."""

import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np

from benchmarks import dong_source_harmonics as d


class TestDongSourceHarmonics(unittest.TestCase):
    def test_squared_distortion_intervals(self):
        e = d.energy([[1, 2], [3, 4]])
        self.assertEqual(e, [10.0, 20.0])
        missing, share = d.residual(e, [25.0, 36.0])
        self.assertEqual(missing, [5.0, 26.0])
        self.assertAlmostEqual(share[0], 0.2)
        self.assertAlmostEqual(share[1], 26 / 36)
        self.assertEqual(d.residual([1.0, 10.0], [5.0, 9.0])[0], [0.0, 8.0])
        with self.assertRaisesRegex(ValueError, "exceed"):
            d.residual([10.0, 20.0], [1.0, 9.0])
        with self.assertRaises(ValueError):
            d.energy([[float("nan"), 1]])

    def test_blue_bar_envelope_and_disconnected_artifact(self):
        image = np.full((150, 550, 3), 255, dtype=np.uint8)
        image[90:141, 98:103] = [40, 90, 190]
        cal = ((100,), 140, 40, 1.0, 40, 1.0)
        result = d.bar_bounds(image, 150, cal, 0)
        self.assertLess(result["amplitude_pct"][0], 0.5)
        self.assertGreater(result["amplitude_pct"][1], 0.5)
        image[41:43, 98:103] = [40, 90, 190]
        with self.assertRaisesRegex(ValueError, "Ambiguous"):
            d.bar_bounds(image, 150, cal, 0)

    def test_wrong_source_before_optional_tools(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "source.pdf").write_bytes(b"invalid")
            with patch.object(d.shutil, "which", side_effect=AssertionError("not allowed")):
                with self.assertRaisesRegex(ValueError, "identity/size"):
                    d.read_sources(root)

    def test_no_cross_metric_comparison(self):
        a = dict(figure=6, kind="simulation_phase_current", selected_orders=[5, 7], method="A")
        b = {**a, "figure": 12, "kind": "torque_dc_normalized", "method": "B"}
        with self.assertRaisesRegex(ValueError, "different source figure"):
            d.comparison(a, b)

    def test_exact_author_source_if_available(self):
        root = os.getenv("OEAL_DONG_HARMONIC_SOURCE")
        if not root:
            self.skipTest("Operator-supplied exact publisher PDF/JPEG fixture not configured")
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "result"
            r = d.run(root, out)
            self.assertEqual(len(r["panels"]), 9)
            self.assertEqual(len(r["comparisons"]), 9)
            self.assertEqual(sum(len(p["bars"]) for p in r["panels"]), 84)
            panels = [p for p in r["panels"] if p["figure"] != 12]
            self.assertGreater(min(p["unseen_energy_fraction"][0] for p in panels), 0.76)
            c = next(
                c
                for c in r["comparisons"]
                if c["figure"] == 11
                and c["from_method"] == "CQCD-MPCC"
                and c["to_method"] == "IQCD-MPCC"
            )
            self.assertTrue(
                all(lo > 0 for lo, hi in c["selected_order_amplitude_reduction_pct"].values())
            )
            self.assertFalse(r["raw_author_fft_or_waveforms_verified"])
            self.assertEqual(r["scientific_acceptance"], "not_evaluated")
            self.assertEqual(d.run(root, out, True), r)
            (out / "extra.txt").write_text("tamper")
            with self.assertRaisesRegex(ValueError, "inventory"):
                d.run(root, out, True)


if __name__ == "__main__":
    unittest.main()

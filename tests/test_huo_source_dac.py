import json
import math
import os
import tempfile
import unittest
from pathlib import Path

import numpy as np

from benchmarks import huo_source_dac as h


class HuoSourceDacTest(unittest.TestCase):
    def test_hash_preflight(self):
        with tempfile.TemporaryDirectory() as temp:
            p = Path(temp) / "source.pdf"
            p.write_bytes(b"bad")
            with self.assertRaisesRegex(ValueError, "identity"):
                h.read_images(p)
            p.write_bytes(b"x" * h.PDF_BYTES)
            with self.assertRaisesRegex(ValueError, "hash"):
                h.read_images(p)

    def test_independent_harmonic_and_coverage(self):
        t = np.linspace(0, 0.02, 201)
        f = 250.0
        r = np.sin(2 * np.pi * f * t)
        y = 0.8 * np.sin(2 * np.pi * f * t - math.pi / 4)
        a, _, e = h.harmonic(t, r, f)
        b, _, e2 = h.harmonic(t, y, f)
        self.assertAlmostEqual(abs(b / a), 0.8)
        self.assertAlmostEqual(-np.angle(b / a, deg=True), 45.0)
        self.assertLess(max(e, e2), 1e-10)
        with self.assertRaisesRegex(ValueError, "coverage"):
            h.harmonic(t, np.full(len(t), np.nan), f)
        with self.assertRaisesRegex(ValueError, "coverage"):
            h.representative(np.zeros((20, 20), dtype=bool), 10.0, 0.1, "median")

    def test_color_masks(self):
        x = np.array([[[220, 230, 20], [60, 160, 150], [255, 255, 255]]])
        self.assertEqual(h.trace_mask(x, "reference", 35).tolist(), [[True, False, False]])
        self.assertEqual(h.trace_mask(x, "feedback", 35).tolist(), [[False, True, False]])
        with self.assertRaises(ValueError):
            h.trace_mask(x, "unknown", 20)

    @unittest.skipUnless(os.environ.get("OEAL_HUO_SOURCE_PDF"), "exact source absent")
    def test_actual_source_and_tamper(self):
        p = Path(os.environ["OEAL_HUO_SOURCE_PDF"])
        with tempfile.TemporaryDirectory() as temp:
            a, b = (Path(temp) / n for n in ("a", "b"))
            h.run(p, a)
            h.run(p, b)
            self.assertEqual((a / "result.json").read_bytes(), (b / "result.json").read_bytes())
            self.assertEqual((a / "receipt.json").read_bytes(), (b / "receipt.json").read_bytes())
            h.run(p, a, verify=True)
            r = json.loads((a / "result.json").read_text())
            self.assertEqual(len(r["panels"]), 6)
            self.assertTrue(all(v["variant_count"] == 36 for v in r["panels"].values()))
            self.assertTrue(
                all(
                    v["high_frequency_to_visible_low_frequency_gain"][0] > math.sqrt(0.5)
                    for v in r["conditional_gain_ratio"].values()
                )
            )
            self.assertFalse(r["panels"]["12b"]["printed_phase_in_guard"])
            self.assertFalse(r["independent_hardware_validation"])
            (a / "result.json").write_text("{}")
            with self.assertRaisesRegex(ValueError, "replay mismatch"):
                h.run(p, a, verify=True)


if __name__ == "__main__":
    unittest.main()

import importlib.util
import os
import shutil
import tempfile
import unittest
from pathlib import Path

import numpy as np

from benchmarks.fang_source_plateaus import load_images, run, vertical_edge

PDF = os.environ.get("OEAL_FANG_PDF")
SOURCE_DEPS = shutil.which("pdfimages") is not None and all(
    importlib.util.find_spec(s) is not None for s in ("PIL", "scipy")
)


class FangSourcePlateauTest(unittest.TestCase):
    def test_known_synthetic_vertical_edge_and_negative(self):
        a = np.full((100, 100, 3), 255, dtype=np.int16)
        a[20:80, 48:53] = 0
        self.assertEqual(vertical_edge(a, 50, 20, 80, "black"), (48, 52))
        a[:] = 255
        with self.assertRaisesRegex(ValueError, "not identifiable"):
            vertical_edge(a, 50, 20, 80, "black")

    @unittest.skipUnless(PDF and SOURCE_DEPS, "operator exact PDF / optional source dependencies")
    def test_actual_source_midpoints_and_native_negatives(self):
        r = run(Path(PDF))
        self.assertFalse(r["scope"]["science"])
        self.assertFalse(r["scope"]["hardware"])
        self.assertTrue(r["scope"]["no_fit_to_midpoints"])
        for row in r["fig9_timing"].values():
            self.assertLessEqual(row["red_delay_ms"][0], 0.1)
            self.assertGreaterEqual(row["red_delay_ms"][1], 0.1)
            self.assertLessEqual(row["blue_delay_ms"][0], 0.2)
            self.assertGreaterEqual(row["blue_delay_ms"][1], 0.2)
        c = r["source_midpoint_comparisons"]
        self.assertEqual(set(c), {"12a", "12b", "12c", "12d"})
        self.assertEqual(sum(v["eligible_midpoints"] for v in c.values()), 60)
        self.assertEqual(sum(v["native_start_in_display_envelope"] for v in c.values()), 14)
        self.assertEqual(sum(v["native_next_in_display_envelope"] for v in c.values()), 16)
        self.assertLess(c["12c"]["source_visible_midpoint_span_a"][0], -0.05)
        self.assertGreaterEqual(c["12c"]["native_comparable_midpoint_span_a"][0], 0.0)
        self.assertGreater(c["12c"]["native_start_max_distance_outside_a"], 0.4)
        self.assertGreater(c["12d"]["native_start_max_distance_outside_a"], 0.15)

    @unittest.skipUnless(PDF and SOURCE_DEPS, "operator exact PDF / optional source dependencies")
    def test_exact_pdf_same_size_tamper_and_alias(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "source.pdf"
            raw = bytearray(Path(PDF).read_bytes())
            raw[len(raw) // 2] ^= 1
            path.write_bytes(raw)
            with self.assertRaisesRegex(ValueError, "PDF identity differs"):
                load_images(path)
            path.unlink()
            path.symlink_to(Path(PDF))
            with self.assertRaisesRegex(ValueError, "unlinked"):
                load_images(path)

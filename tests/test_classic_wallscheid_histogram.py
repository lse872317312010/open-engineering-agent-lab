import builtins
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np

from benchmarks import classic_wallscheid_histogram as wall


class WallscheidHistogram(unittest.TestCase):
    def test_box_mean(self):
        lo, hi = wall.moment_bounds(np.array([-1.0, 1.0]), np.array([10.0, 10.0]), 0.1)
        self.assertAlmostEqual(lo, -0.2)
        self.assertAlmostEqual(hi, 0.2)

    @unittest.skipUnless(os.environ.get("OEAL_WALLSCHEID_PDF"), "exact authorized source required")
    def test_original_figures(self):
        r = wall.run(Path(os.environ["OEAL_WALLSCHEID_PDF"]))
        ftp = {x["node"]: x for x in r["panels"]["8"]}
        self.assertEqual(len(ftp), 4)
        self.assertTrue(all(x["approximate_mass_complete"] for x in ftp.values()))
        self.assertLess(ftp["PM"]["histogram_mean_interval_c"][1], 0)
        self.assertGreater(ftp["PM"]["trace_mean_interval_c"][0], 0)
        self.assertFalse(ftp["PM"]["histogram_bias_overlap"])
        self.assertTrue(ftp["PM"]["trace_bias_overlap"])
        self.assertFalse(ftp["ST"]["histogram_bias_overlap"])
        self.assertFalse(r["panels"]["9"][-1]["approximate_mass_complete"])
        self.assertFalse(r["hardware_acceptance"])

    def test_wrong_pdf(self):
        with tempfile.TemporaryDirectory() as t:
            p = Path(t) / "wrong.pdf"
            p.write_bytes(b"not the exact PDF")
            original_import = builtins.__import__

            def without_optional(name, *args, **kwargs):
                if name.split(".")[0] in {"fitz", "pymupdf"}:
                    raise ModuleNotFoundError(name)
                return original_import(name, *args, **kwargs)

            with (
                patch("builtins.__import__", side_effect=without_optional),
                self.assertRaisesRegex(ValueError, "exact authorized source required"),
            ):
                wall.run(p)

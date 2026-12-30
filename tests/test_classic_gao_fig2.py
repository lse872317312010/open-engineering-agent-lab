"""Source-bound Fig. 2 gate; actual author PDF is optional and never bundled."""

import builtins
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from benchmarks import classic_gao_fig2 as gao


class GaoFig2(unittest.TestCase):
    def test_wrong_source_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "wrong.pdf"
            source.write_bytes(b"%PDF-1.7\nwrong source")
            original_import = builtins.__import__

            def without_optional(name, *args, **kwargs):
                if name.split(".")[0] in {"PIL", "scipy"}:
                    raise ModuleNotFoundError(name)
                return original_import(name, *args, **kwargs)

            with (
                patch("builtins.__import__", side_effect=without_optional),
                self.assertRaisesRegex(ValueError, "exact source PDF required"),
            ):
                gao.experiment(source)

    @unittest.skipUnless(os.environ.get("OEAL_GAO_PDF"), "authorized exact PDF required")
    def test_actual_held_plot(self):
        r = gao.experiment(Path(os.environ["OEAL_GAO_PDF"]))
        self.assertEqual((r["positive_marks"], r["negative_marks"]), (16, 15))
        self.assertFalse(r["hardware_acceptance"])
        self.assertEqual(r["scientific_acceptance"], "not_evaluated")
        self.assertAlmostEqual(r["scores"]["printed_eq8"]["rmspe"], 0.01772083746, places=6)
        self.assertAlmostEqual(r["scores"]["positive_only_eq8"]["rmspe"], 0.02872346153, places=6)
        self.assertAlmostEqual(
            r["scores"]["positive_only_linear_control"]["rmspe"], 0.05163880148, places=6
        )
        for score in r["scores"].values():
            lo, hi = score["rmspe_interval"]
            self.assertLessEqual(lo, score["rmspe"])
            self.assertGreaterEqual(hi, score["rmspe"])

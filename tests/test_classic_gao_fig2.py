"""Source-bound Fig. 2 gate; actual author PDF is optional and never bundled."""

import os
import tempfile
import unittest
from pathlib import Path

from benchmarks import classic_gao_fig2 as gao


class GaoFig2(unittest.TestCase):
    def test_wrong_source_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "wrong.pdf"
            source.write_bytes(b"%PDF-1.7\nwrong source")
            with self.assertRaises(ValueError):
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

import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from benchmarks import classic_jansen_fig10 as jansen


class JansenFig10(unittest.TestCase):
    def test_ratio_box(self):
        self.assertEqual(jansen.ratio_box([2.0, 4.0], [0.2, 0.4], 2), [0.025, 0.1])
        self.assertEqual(jansen.ratio_box([2.0, 4.0], [0.2, 0.4], 1), [0.05, 0.2])
        with self.assertRaises(ValueError):
            jansen.ratio_box([0.0, 1.0], [0.2, 0.4], 2)

    @unittest.skipUnless(os.environ.get("OEAL_JANSEN_PDF"), "exact authorized source required")
    def test_original(self):
        r = jansen.run(Path(os.environ["OEAL_JANSEN_PDF"]))
        self.assertEqual(len(r["records"]), 9)
        self.assertEqual(r["full_overlap_count"], 0)
        self.assertEqual(r["half_overlap_count"], 9)
        self.assertEqual(r["ratio_markers_unresolved_count"], 6)
        checks = [
            v["native_generated_ideal_ratio_checks"]
            for v in r["records"]
            if "native_generated_ideal_ratio_checks" in v
        ]
        self.assertEqual([x["carrier_hz"] for x in checks], [500.0, 1000.0])
        for c in checks:
            self.assertFalse(c["branches"]["full"]["overlaps_display_ratio"])
            self.assertTrue(c["branches"]["half"]["overlaps_display_ratio"])
            for branch in c["branches"].values():
                self.assertLess(branch["error"], 1e-12)
        self.assertFalse(r["hardware_acceptance"])
        self.assertFalse(r["original_experiment_reproduction"])

    def test_exclusive_result_and_verify(self):
        payload = {"scope": "mock write contract, not source evidence"}
        with tempfile.TemporaryDirectory() as t, patch.object(jansen, "run", return_value=payload):
            output = Path(t) / "new.json"
            args = ["--source-pdf", "unused.pdf", "--out", str(output)]
            self.assertEqual(jansen.main(args), 0)
            original = output.read_bytes()
            self.assertEqual(jansen.main(args + ["--verify-only"]), 0)
            with self.assertRaises(SystemExit):
                jansen.main(args)
            self.assertEqual(original, output.read_bytes())
            output.write_bytes(original + b" ")
            with self.assertRaises(SystemExit):
                jansen.main(args + ["--verify-only"])

    def test_wrong_pdf(self):
        with tempfile.TemporaryDirectory() as t:
            p = Path(t) / "wrong.pdf"
            p.write_bytes(b"wrong source")
            with patch("builtins.__import__", side_effect=AssertionError("unexpected import")):
                with self.assertRaisesRegex(ValueError, "exact authorized source required"):
                    jansen.run(p)

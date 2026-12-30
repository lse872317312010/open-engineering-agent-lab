import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np

from benchmarks import classic_letien_fig12 as replay


class LeTienFig12(unittest.TestCase):
    def test_multivalued_path_preserved(self):
        from types import SimpleNamespace

        def p(x, y):
            return SimpleNamespace(x=x, y=y)

        lo, hi, counts = replay.intersections(
            [("l", p(0, 1), p(2, 1)), ("l", p(2, -1), p(0, -1))],
            np.array([0.5, 1.5, 2.5]),
            16,
        )
        self.assertEqual(counts.tolist(), [2, 2, 0])
        self.assertEqual(lo[:2].tolist(), [-1, -1])
        self.assertEqual(hi[:2].tolist(), [1, 1])
        result = replay.score(lo, hi, counts, 0, 1)
        self.assertEqual(result["coverage"], 2)
        self.assertEqual(result["rms_interval_deg"][0], 0)
        self.assertGreater(result["rms_interval_deg"][1], 1)

    @unittest.skipUnless(os.environ.get("OEAL_LETIEN_PDF"), "exact authorized source required")
    def test_original(self):
        result = replay.run(Path(os.environ["OEAL_LETIEN_PDF"]))
        self.assertEqual(len(result["panels"]), 7)
        self.assertFalse(result["hardware_acceptance"])
        self.assertFalse(result["original_experiment_reproduction"])
        for joint in result["panels"]:
            self.assertTrue(joint["observer_rms_separated_lower"])
            for key in ("observer", "uncompensated"):
                self.assertEqual(joint[key]["coverage"], 521)
                self.assertLess(joint[key]["subdivision_rms_difference_deg"], 0.00001)
        for joint in result["panels"][1:3]:
            self.assertLess(
                joint["observer"]["late_display_window"]["signed_mean_interval_deg"][1], 0
            )

    def test_exclusive_result_and_verify(self):
        payload = {"scope": "mock write contract, not source evidence"}
        with tempfile.TemporaryDirectory() as t, patch.object(replay, "run", return_value=payload):
            output = Path(t) / "new.json"
            args = ["--source-pdf", "unused.pdf", "--out", str(output)]
            self.assertEqual(replay.main(args), 0)
            original = output.read_bytes()
            self.assertEqual(replay.main(args + ["--verify-only"]), 0)
            with self.assertRaises(SystemExit):
                replay.main(args)
            self.assertEqual(original, output.read_bytes())
            output.write_bytes(original + b" ")
            with self.assertRaises(SystemExit):
                replay.main(args + ["--verify-only"])

    def test_wrong_pdf(self):
        with tempfile.TemporaryDirectory() as t:
            path = Path(t) / "wrong.pdf"
            path.write_bytes(b"wrong source")
            with patch("builtins.__import__", side_effect=AssertionError("unexpected import")):
                with self.assertRaisesRegex(ValueError, "exact authorized source required"):
                    replay.run(path)

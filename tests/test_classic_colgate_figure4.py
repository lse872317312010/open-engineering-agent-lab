import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from benchmarks import classic_colgate_figure4 as colgate


class ColgateFig4(unittest.TestCase):
    def test_eq1_independent(self):
        for period in (0.001, 0.01):
            for tau in (0.0, 0.005):
                for b in (-0.3, 0.0, 0.3):
                    self.assertAlmostEqual(
                        colgate.grid_required_b(300, b, period, tau),
                        colgate.required_b(300, b, period, tau),
                        places=9,
                    )
        # Negative virtual damping uses the DC constraint; lowpass does NOT relax it.
        self.assertAlmostEqual(colgate.required_b(300, -0.3, 0.001, 0.005), 0.45)
        self.assertLess(colgate.required_b(300, 0.3, 0.001, 0.005), 0.45)

    def test_display_box_crossing_zero(self):
        lo, hi = colgate.marker_box(100, 0.0, 2.0, 0.02, 0.001, 0.005)
        self.assertAlmostEqual(lo, 0.049)
        self.assertAlmostEqual(hi, 0.071)

    @unittest.skipUnless(os.environ.get("OEAL_COLGATE_PDF"), "exact authorized source required")
    def test_original(self):
        result = colgate.run(Path(os.environ["OEAL_COLGATE_PDF"]))
        self.assertEqual(len(result["groups"]), 16)
        self.assertEqual(len(result["markers"]), 102)
        self.assertEqual(result["engaged_positive_marker_count"], 48)
        self.assertEqual(
            result["damper_only_insufficiency_sensitivity"], {"0.198": 42, "0.22": 39, "0.242": 38}
        )
        self.assertEqual(result["generated_component_checks"], 32)
        self.assertLess(result["max_generated_component_error"], 1e-12)
        self.assertLess(result["max_eq1_grid_error"], 1e-8)
        self.assertTrue(
            all(
                x["peak_k_separated_higher"] and x["positive_B_extent_separated_higher"]
                for x in result["damper_paired_display_comparisons"]
            )
        )
        self.assertFalse(result["hardware_acceptance"])
        self.assertFalse(result["original_experiment_reproduction"])

    def test_exclusive_result_and_verify(self):
        payload = {"scope": "mock write contract, not source evidence"}
        with tempfile.TemporaryDirectory() as t, patch.object(colgate, "run", return_value=payload):
            output = Path(t) / "new.json"
            args = ["--source-pdf", "unused.pdf", "--out", str(output)]
            self.assertEqual(colgate.main(args), 0)
            original = output.read_bytes()
            self.assertEqual(colgate.main(args + ["--verify-only"]), 0)
            with self.assertRaises(SystemExit):
                colgate.main(args)
            self.assertEqual(original, output.read_bytes())
            output.write_bytes(original + b" ")
            with self.assertRaises(SystemExit):
                colgate.main(args + ["--verify-only"])

    def test_wrong_pdf(self):
        with tempfile.TemporaryDirectory() as t:
            path = Path(t) / "wrong.pdf"
            path.write_bytes(b"wrong source")
            with patch("builtins.__import__", side_effect=AssertionError("unexpected import")):
                with self.assertRaisesRegex(ValueError, "exact authorized source required"):
                    colgate.run(path)

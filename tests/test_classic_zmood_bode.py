import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from benchmarks import classic_zmood_bode as zmood


class ZmoodBode(unittest.TestCase):
    def test_independent_state_reference(self):
        for branch in zmood.BRANCHES:
            for w in (10.0, 100.0, zmood.W0, 1000.0):
                self.assertLess(
                    abs(zmood.response(w, branch) - zmood.state_response(w, branch)), 1e-12
                )
        self.assertAlmostEqual(abs(zmood.response(zmood.W0, "printed_eq10")), 11.0)
        self.assertAlmostEqual(abs(zmood.response(zmood.W0, "double_numerator")), 21.0)
        self.assertAlmostEqual(abs(zmood.response(zmood.W0, "half_denominator_damping")), 21.0)

    @unittest.skipUnless(os.environ.get("OEAL_ZMOOD_PDF"), "exact authorized source required")
    def test_source_figures(self):
        r = zmood.run(Path(os.environ["OEAL_ZMOOD_PDF"]))
        self.assertEqual(
            r["fig9_overlap_counts"],
            {"printed_eq10": 1, "double_numerator": 14, "half_denominator_damping": 2},
        )
        self.assertLess(r["fig9_peak_predictions_db"]["printed_eq10"], r["fig9_peak_display_db"][0])
        self.assertLess(r["max_state_reference_error"], 1e-12)
        cases = r["fig11_cases"]
        self.assertFalse(cases["paper_table_5mH_full_bus"]["overlap_display_crossover"])
        self.assertTrue(cases["half_bus_5mH_sensitivity"]["overlap_display_crossover"])
        self.assertFalse(cases["half_bus_5mH_sensitivity"]["overlap_display_plateau"])
        self.assertTrue(cases["full_bus_10mH_sensitivity"]["overlap_display_crossover"])
        self.assertTrue(cases["full_bus_10mH_sensitivity"]["overlap_display_plateau"])
        self.assertGreater(r["fig11_text_crossover_hz"], r["fig11_display_crossover_hz"][1])
        self.assertEqual(r["table_I_eq13_pwm_critical_kp"], r["table_I_kp"])
        self.assertFalse(r["hardware_acceptance"])
        self.assertFalse(r["original_experiment_reproduction"])

    def test_exclusive_result_and_verify(self):
        payload = {"scope": "mock write contract, not source evidence"}
        with tempfile.TemporaryDirectory() as t, patch.object(zmood, "run", return_value=payload):
            output = Path(t) / "new.json"
            args = ["--source-pdf", "unused.pdf", "--out", str(output)]
            self.assertEqual(zmood.main(args), 0)
            original = output.read_bytes()
            self.assertEqual(zmood.main(args + ["--verify-only"]), 0)
            with self.assertRaises(SystemExit):
                zmood.main(args)
            self.assertEqual(original, output.read_bytes())
            output.write_bytes(original + b" ")
            with self.assertRaises(SystemExit):
                zmood.main(args + ["--verify-only"])

    def test_wrong_pdf(self):
        with tempfile.TemporaryDirectory() as t:
            path = Path(t) / "wrong.pdf"
            path.write_bytes(b"not exact source")
            with patch("builtins.__import__", side_effect=AssertionError("unexpected import")):
                with self.assertRaisesRegex(ValueError, "exact authorized source required"):
                    zmood.run(path)

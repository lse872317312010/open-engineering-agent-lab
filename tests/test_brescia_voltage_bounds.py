import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from benchmarks import brescia_voltage_bounds as m


class VoltageBoundsTest(unittest.TestCase):
    def test_source_conditioned_bound(self):
        r = m.replay()
        self.assertEqual(len(r["rows"]), 72)
        self.assertEqual(r["full_rank_pairs"], 68)
        self.assertEqual(r["ratio_allowed_pairs"], 68)
        self.assertEqual(r["voltage_bound_accepted_pairs"], 42)
        self.assertEqual(r["zero_voltage_false_admission_pairs"], 26)
        self.assertEqual(r["mismatch_uncovered_accepted_pairs"], 36)
        self.assertEqual(r["independent_corner_checks"], 272)
        self.assertFalse(r["source_pdf_binary_available"])
        self.assertFalse(r["native_replayed"])
        self.assertFalse(r["original_AOC_selection_reproduced"])
        for row in r["rows"]:
            if row["rank"] == 2:
                self.assertAlmostEqual(row["voltage_R_bound_ohm"], row["worst_corner_R_ohm"])
                self.assertAlmostEqual(row["voltage_flux_bound_Wb"], row["worst_corner_flux_Wb"])
                self.assertAlmostEqual(row["same_model_R_ohm"], 0.67)
                self.assertLess(row["max_eq16_independent_residual_ohm"], 1e-11)
        for s in r["selections"]:
            self.assertIn(s["selected_b"], s["tied_minimizer_B"])

    def test_exact_strict_ratio_boundary_and_invalid(self):
        r = m.replay()["boundary_cases"]
        self.assertEqual([v["r"] for v in r], [0.899, 0.9, 1.0, 1.1, 1.101])
        self.assertEqual([v["ratio_guard"] for v in r], [True, False, False, False, True])
        self.assertTrue(all(not v["accepted"] for v in r))
        self.assertEqual(r[2]["rank"], 1)
        for a in ((0, 1), (100, 0), (float("nan"), 1), (100, float("inf"))):
            with self.assertRaises(ValueError):
                m.pair(a, (100, -1))

    def test_source_pin_and_atomic_output(self):
        with patch.dict(m.PINS, {"docs/brescia-voltage-bounds.md": "0" * 64}):
            with self.assertRaises(ValueError):
                m.replay()
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "out.json"
            args = ["--output", str(p)]
            m.main(args)
            b = p.read_bytes()
            m.main([*args, "--verify-only"])
            with self.assertRaises(ValueError):
                m.main(args)
            self.assertEqual(p.read_bytes(), b)
            q = Path(tmp) / "fail.json"
            with patch.object(m, "replay", side_effect=ValueError("fail")):
                with self.assertRaises(ValueError):
                    m.main(["--output", str(q)])
            self.assertFalse(q.exists())

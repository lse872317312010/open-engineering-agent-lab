import importlib.util
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np

from benchmarks import gier_s7_refactoring as g


class TestGierS7(unittest.TestCase):
    def test_crossing_keeps_multiple_adjacent_candidates(self):
        np.testing.assert_array_equal(g.crossing(np.array([0.0, 2.0, 1.0, 3.0]), 1.5), [0, 1, 2])
        np.testing.assert_array_equal(g.crossing(np.array([0.0, 2.0, 1.0, 3.0]), 0.5), [0])
        np.testing.assert_array_equal(g.crossing(np.array([0.0, 2.0, 1.0, 3.0]), 4.0), [])
        np.testing.assert_array_equal(g.crossing(np.array([0.0, 1.0, 1.0, 2.0]), 1.0), [0, 1, 2])
        with self.assertRaises(ValueError):
            g.crossing(np.array([0.0, np.nan]), 0.5)

    def test_bad_source_before_optional_decode(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "wrong.zip"
            p.write_bytes(b"bad source")
            with self.assertRaises(ValueError):
                g.load(p)

    def test_atomic_fresh_identity_and_failure(self):
        with tempfile.TemporaryDirectory() as d:
            s, out = Path(d) / "source.zip", Path(d) / "result.json"
            s.write_bytes(b"source")
            with patch.object(g, "replay", return_value={"result": 1}):
                args = ["--companion", str(s), "--output", str(out)]
                g.main(args)
                first = out.read_bytes()
                g.main([*args, "--verify-only"])
                with self.assertRaises(ValueError):
                    g.main(args)
                with self.assertRaises(ValueError):
                    g.main(["--companion", str(s), "--output", str(s), "--verify-only"])
                self.assertEqual(out.read_bytes(), first)
            with patch.object(g, "replay", side_effect=ValueError("reject")):
                fresh = Path(d) / "fresh.json"
                with self.assertRaises(ValueError):
                    g.main(["--companion", str(s), "--output", str(fresh)])
                self.assertFalse(fresh.exists())
            self.assertEqual(s.read_bytes(), b"source")

    @unittest.skipUnless(os.environ.get("OEAL_GIER_S7_COMPANION"), "operator-local source")
    @unittest.skipUnless(importlib.util.find_spec("openpyxl"), "optional XLSX reader")
    @unittest.skipUnless(importlib.util.find_spec("scipy"), "optional MAT reader")
    def test_actual_source(self):
        p = Path(os.environ["OEAL_GIER_S7_COMPANION"])
        before = g.sha(p.read_bytes())
        r = g.replay(p)
        self.assertEqual(g.sha(p.read_bytes()), before)
        self.assertEqual(r["finite_cells_per_map"], 8064)
        self.assertEqual(r["missing_cells_per_map"], 6813)
        self.assertEqual(
            r["crossing_counts"],
            dict(no_crossing=0, multi_crossing=50, unique_nondegenerate=8014, flat=0),
        )
        self.assertEqual(r["raw_nonmonotonic_rows"], 118)
        self.assertTrue(r["multiple_segments_zero_torque_only"])
        self.assertEqual(r["multiple_segments_speed_range_rpm"], [12100, 17000])
        self.assertEqual(r["raw_flat_zero_segments"], 160)
        self.assertLess(r["copper_AC_DC_sum_residual_W"]["max_abs"], 2e-11)
        q = r["efficiency_independent_ratio"]
        self.assertEqual(q["above_pp"], {"1": 170, "5": 130, "10": 31})
        self.assertEqual(q["zero_power_count"], 257)
        self.assertEqual(q["denominator_zero_count"], 1)
        self.assertAlmostEqual(q["worst"]["signed_residual_pp"], -47.05888350377283)
        self.assertEqual(q["positive_power"]["count"], 7807)
        b = q["worst_bracket"]
        self.assertAlmostEqual(
            b["interpolated_efficiency_percent"], q["worst"]["source_percent"], places=11
        )
        self.assertAlmostEqual(b["interpolated_loss_W"], q["worst"]["loss_W"], places=10)
        self.assertFalse(r["source_optimizer_recovered"])


if __name__ == "__main__":
    unittest.main()

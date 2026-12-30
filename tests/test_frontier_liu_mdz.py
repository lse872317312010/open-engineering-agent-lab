"""Source geometry, recurrence, epoch and source-byte gates."""

import importlib.util
import os
import tempfile
import unittest
from pathlib import Path

import numpy as np

from benchmarks import frontier_liu_mdz as mdl


class LiuMDZTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.result = mdl.replay()

    def test_source_geometry_and_native_linear_domain(self):
        g = self.result["grid"]
        self.assertEqual(g["grid_points"], 10086)
        self.assertEqual(g["originally_measurable"], 4608)
        self.assertEqual(g["oeal_linear_region_points"], 7530)
        self.assertLess(g["global_nearest_distance_error_pu"], 1e-12)
        self.assertLess(g["eq2_native_vector_error_pu"], 1e-12)
        self.assertLess(g["oeal_svpwm_duty_error"], 1e-12)
        self.assertEqual(g["table2_native_kcl_error_A"], 0)
        self.assertLess(g["sampling_shortfall_s"], 1e-14)
        for bad in ([float("nan"), 0.0], [0.7, 0.0], [0.0]):
            with self.assertRaises(ValueError):
                mdl.map_near(bad)

    def test_native_and_epoch_negative(self):
        r = self.result
        self.assertEqual(r["native_periods"], 162)
        self.assertEqual(r["native_half_segment_subholds"], 2268)
        self.assertLess(r["native_reference_max_error_A"], 1e-10)
        self.assertLess(r["compiler_recurrence_max_error_pu"], 1e-12)
        self.assertLess(r["max_same_epoch_error_A"], 1e-12)
        self.assertGreater(r["max_mixed_epoch_error_A"], 0.10)
        self.assertEqual(r["closed_loop_admission"], "blocked")

    def test_two_cycle_balance_feasibility_and_nonidentical_current(self):
        d = {(tuple(x["ref_pu"]), x["mode"]): x for x in self.result["runs"]}
        for ref in ((0.0, 0.0), (0.05, 0.0), (0.2, 0.01)):
            r = d[ref, "RACS"]
            self.assertEqual(r["measurement_cycles"], 10)
            self.assertEqual(r["racs_completed_pairs"], 10)
            self.assertLess(r["max_racs_pair_balance_pu"], 1e-12)
            self.assertGreater(r["max_racs_pair_vs_average_current_A"], 1e-5)
        self.assertEqual(d[(0.35, 0.1), "RACS"]["measurement_cycles"], 20)
        self.assertFalse(d[(0.35, 0.1), "RACS"]["racs_mdz_alternation"])
        for mode in ("IDCS", "RACS"):
            bad = d[(0.66, 0.0), mode]
            self.assertEqual(bad["cycles"], 1)
            self.assertIn("outside hexagon", bad["stopped"])
            self.assertIsNone(bad["max_racs_pair_balance_pu"])
            self.assertIsNone(bad["max_racs_pair_vs_average_current_A"])
        self.assertFalse(mdl.allowed(np.array([0.6995213548685035, -0.08])))

    def test_wrong_original_before_optional_import(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "source.pdf").write_bytes(b"%PDF-wrong")
            with self.assertRaisesRegex(ValueError, "wrong original publisher PDF"):
                mdl.figures(root)

    @unittest.skipUnless(os.environ.get("OEAL_LIU_MDZ_SOURCE_DIR"), "exact local source absent")
    def test_actual_source_bytes(self):
        self.assertEqual(
            set(mdl.source_bytes(Path(os.environ["OEAL_LIU_MDZ_SOURCE_DIR"]))), {15, 18, 21}
        )

    @unittest.skipUnless(
        os.environ.get("OEAL_LIU_MDZ_SOURCE_DIR") and importlib.util.find_spec("PIL"),
        "original figures/Pillow absent",
    )
    def test_original_figure_scope(self):
        r = mdl.figures(Path(os.environ["OEAL_LIU_MDZ_SOURCE_DIR"]))
        self.assertEqual(len(r["plotted_error_envelopes"]), 8)
        self.assertTrue(
            all(t["conditional_visible_consistency"] for t in r["plotted_error_envelopes"])
        )
        self.assertGreater(r["plotted_error_envelopes"][0]["clipped_columns"], 0)
        self.assertTrue(all(t["time_consistent"] for t in r["zero_speed_cursor_check"]))


if __name__ == "__main__":
    unittest.main()

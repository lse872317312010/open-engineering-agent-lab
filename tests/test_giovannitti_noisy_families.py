import importlib.util
import os
import tempfile
import unittest
from pathlib import Path

import numpy as np

from benchmarks import giovannitti_noisy_families as m

SOURCE = os.environ.get("OEAL_GIOV_NOISY_SOURCE")
HAS_OPENPYXL = importlib.util.find_spec("openpyxl") is not None


class GiovannittiNoisyTest(unittest.TestCase):
    def test_independent_noise_math_and_alignment_guards(self):
        x = np.asarray([-2.0, -1.0, 1.0, 2.0])
        y = 1.5 * x
        r = m.relation(x, y)
        self.assertTrue(r["proportional"])
        self.assertFalse(r["exactly_equal"])
        self.assertAlmostEqual(r["scale"], 1.5)
        self.assertTrue(m.relation(x, x.copy())["exactly_equal"])
        self.assertFalse(m.relation(x, -x)["proportional"])
        for v in (np.zeros(4), np.zeros(3), np.array([1.0, 2.0, 3.0, np.nan])):
            with self.assertRaises(ValueError):
                m.relation(v, x)
        score, gap = m.decomposition(x, y)
        self.assertAlmostEqual(score, 0.625)
        self.assertLess(gap, 1e-12)
        with self.assertRaises(ValueError):
            m.decomposition(x, y[:-1])
        self.assertEqual(m.ranking_inversions([1.0, 2.0, 3.0], [2.0, 1.0, 3.0]), 1)

    def test_families_no_inference_of_independence(self):
        x = np.asarray([-2.0, -1.0, 1.0, 2.0])
        y = np.asarray([1.0, -1.0, -1.0, 1.0])
        noise = {1: x, 2: x.copy(), 3: 1.5 * x, 4: y}
        self.assertEqual(m.families(noise, False), [[1, 2], [3], [4]])
        self.assertEqual(m.families(noise, True), [[1, 2, 3], [4]])
        # Fixture is an arithmetic check, not original author noise.
        self.assertAlmostEqual(m.pooled({1: 1.0, 2: 1.0, 3: 2.0, 4: 3.0}, [[1, 3], [4]]), 2.25)
        with self.assertRaisesRegex(ValueError, "ZIP identity"):
            m.noise_member(b"wrong", 1)

    @unittest.skipUnless(
        SOURCE and HAS_OPENPYXL,
        "exact operator-local author checkout and optional openpyxl required",
    )
    def test_actual_source_families_and_fixed_ranking(self):
        r = m.run(SOURCE)
        n = r["noise"]
        self.assertEqual(n["exact_unique_count"], 14)
        self.assertEqual(n["proportional_family_count"], 13)
        self.assertIn([16, 17], n["exact_duplicate_groups"])
        self.assertIn([3, 16, 17], n["proportional_families"])
        self.assertLess(n["cross_level_high16_low3_times1p5_max_rps"], 1e-10)
        self.assertEqual(r["native_static_outputs"], 144060)
        self.assertEqual(r["fixed_noisy_score_comparisons"], 900)
        self.assertLess(r["max_native_vector_difference_rps"], 1e-10)
        self.assertLess(r["max_squared_error_decomposition_abs_rps2"], 1e-10)
        self.assertEqual(r["clean_selected_by_logged_objective_run"], 9)
        self.assertEqual(r["wrong_clock_worse_fit_file_pairs"], 450)
        self.assertEqual(r["clean_selected_is_best_file_count"], 1)
        self.assertEqual(r["weighted_rankings"]["all_files_RMSE"]["best_fixed_run_tie"], [7, 27])
        self.assertEqual(
            r["weighted_rankings"]["equal_noise_family_RMSE"]["best_fixed_run_tie"], [7, 18, 27]
        )
        s = r["fit_aggregates"][8]["fixed_notebook_clock"]
        self.assertAlmostEqual(s["all_files_RMSE"], 0.15532010384097264, places=12)
        self.assertAlmostEqual(s["equal_noise_family_RMSE"], 0.15465603884667423, places=12)
        self.assertFalse(r["parameter_fit_executed"])
        self.assertFalse(r["hardware_acceptance"])
        self.assertFalse(r["source_true_noisy_backlash_labels_available"])

    @unittest.skipUnless(SOURCE, "exact operator-local author checkout required")
    def test_wrong_source_and_member_tamper(self):
        root = Path(SOURCE).absolute()
        with tempfile.TemporaryDirectory() as tmp:
            alias = Path(tmp) / "alias"
            alias.symlink_to(root, target_is_directory=True)
            with self.assertRaisesRegex(ValueError, "unlinked author"):
                m.source_inputs(alias)
        raw = (root / m.ARCHIVES["1"][0]).read_bytes()
        m.noise_member(raw, 1)
        with self.assertRaisesRegex(ValueError, "ZIP identity"):
            m.noise_member(raw[:-1] + bytes([raw[-1] ^ 1]), 1)
        with self.assertRaisesRegex(ValueError, "ZIP identity"):
            m.noise_member(raw, 2)


if __name__ == "__main__":
    unittest.main()

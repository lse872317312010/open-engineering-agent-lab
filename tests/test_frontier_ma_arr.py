"""Source-note/model, causal epoch, rank, and conditional prediction gates."""

import unittest
from unittest.mock import patch

import numpy as np

from benchmarks import frontier_ma_arr as mdl


class MaARRTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.result = mdl.replay()

    def test_source_and_scope(self):
        self.assertFalse(self.result["source_binary"])
        self.assertFalse(self.result["original_author_data"])
        with patch.object(mdl, "TEXT", mdl.TEXT + "altered"):
            with self.assertRaisesRegex(ValueError, "hash differs"):
                mdl.compile_prediction()

    def test_actual_native_reference(self):
        self.assertEqual(self.result["native_unique_periods"], 2400)
        self.assertGreater(self.result["compiler_probes"], 300)
        self.assertLess(self.result["compiler_difference_max_A"], 1e-12)
        self.assertLess(self.result["independent_augmented_lstsq_max_A"], 1e-8)
        for c in self.result["cases"]:
            self.assertLess(c["native"]["native_exact_max_A"], 1e-9)
            self.assertGreater(c["native"]["reversed_hold_max_A"], 1e-5)

    def test_causal_window(self):
        z = np.arange(22, dtype=float).reshape(11, 2)
        u = 100 + z[:-1]
        h, y = mdl._window(z, u, 9, 4)
        np.testing.assert_array_equal(h[:, :2], z[5:9])
        np.testing.assert_array_equal(h[:, 2:4], u[5:9])
        np.testing.assert_array_equal(y, z[6:10])
        stale, _ = mdl._window(z, u, 9, 4, True)
        np.testing.assert_array_equal(stale[:, 2:4], u[4:8])

    def test_domain_and_conditional_negative(self):
        self.assertEqual(len(self.result["cases"]), 48)
        self.assertEqual(mdl.penalty(8), 5)
        self.assertGreater(mdl.penalty(20), 9)
        self.assertIsNone(mdl.vif(np.ones((20, 5))))
        with self.assertRaises(ValueError):
            mdl.penalty(None)
        with self.assertRaises(ValueError):
            mdl.fit(np.ones((20, 5)), np.zeros((20, 2)), float("nan"))
        for c in self.result["cases"]:
            b = c["branches"]
            if c["excitation"] != "rich":
                self.assertLess(c["minimum_raw_rank"], 5)
                self.assertTrue(all(x["predictions"] == 0 for x in b.values()))
            elif c["noise_variance_A2"] == 0:
                self.assertGreater(c["lambda_above_one"], 0)
                self.assertLess(max(b["ls"]["truth_rmse_A"]), 1e-8)
                self.assertGreater(max(b["eq26"]["truth_rmse_A"]), 0.01)
                self.assertNotEqual(b["eq26"]["truth_rmse_A"], b["mV"]["truth_rmse_A"])


if __name__ == "__main__":
    unittest.main()

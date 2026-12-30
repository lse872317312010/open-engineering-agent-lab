"""Optional exact two-log source test and source-free compiler checks."""

import os
import unittest
from pathlib import Path

import numpy as np

from benchmarks import bauer_direction_transfer as m


class BauerDirection(unittest.TestCase):
    def test_fixed_compiler(self):
        c = np.zeros(41)
        c[0], c[20], c[-1] = 0.1, 0.2, 0.3
        spec = m.compile_fourier(c)
        a = {f"c{i}": 1.0 for i in range(20)} | {f"s{i}": 0.0 for i in range(20)}
        out = spec.step(a)["outputs"]
        self.assertAlmostEqual(out["periodic"], 0.1)
        self.assertAlmostEqual(out["full"], 0.4)
        self.assertAlmostEqual(out["slope"], 0.2 / 185)

    def test_missing_source(self):
        with self.assertRaises(ValueError):
            m.source(Path("/nonexistent-bauer-direction-source"))

    @unittest.skipUnless(
        os.getenv("OEAL_BAUER_DIRECTION_ROOT"), "exact operator-local source required"
    )
    def test_actual(self):
        r = m.run(Path(os.environ["OEAL_BAUER_DIRECTION_ROOT"]))
        self.assertEqual([q["train_direction"] for q in r["results"]], [1, -1])
        for q in r["results"]:
            self.assertEqual(q["train_rows"], 72014)
            self.assertEqual(q["fit"]["rank"], 41)
            self.assertEqual(len(q["comparisons"]), 4)
            a = q["comparisons"][0]
            self.assertGreater(a["full_rmse_rad"], 0.0003)
            self.assertGreater(a["offset_excluded_rmse_rad"], q["fit"]["fit_rmse_rad"])
            self.assertTrue(all(x["compiler_reference_max"] < 1e-12 for x in q["comparisons"]))
        self.assertFalse(r["holdout_fit_or_selection"])
        self.assertTrue(r["author_separate_forward_backward_parameter_sets"])

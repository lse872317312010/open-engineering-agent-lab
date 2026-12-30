"""Effective transfer arithmetic, strict split and optional source-bound replay."""

import importlib.util
import json
import os
import unittest
from pathlib import Path

import numpy as np

from benchmarks import zezula_effective_residual as m


class Contract(unittest.TestCase):
    def test_window_and_lag(self):
        t = np.arange(100) * 0.1
        k = m.window(t, 0.0, (0.5, 2.0))
        self.assertTrue((t[k - 1] >= 0.5).all())
        self.assertTrue((t[k + 1] < 2.0).all())
        with self.assertRaises(ValueError):
            m.window(t, 0.0, (7.0, 9.0))
        with self.assertRaises(ValueError):
            m.design(t, t, k, 2, True)

    def test_rank_and_independent_fit(self):
        f = np.ones(100)
        v = np.ones(100)
        k = np.arange(1, 90)
        with self.assertRaisesRegex(ValueError, "rank/conditioning"):
            m.fit(f, v, k, 0)
        v = np.random.default_rng(17).normal(size=100)
        f = np.zeros(100)
        for i in range(1, 99):
            f[i + 1] = 0.7 * f[i] + 0.3 * v[i - 1] + 0.2
        p = m.fit(f, v, k, 1)
        for key, expected in (("a", 0.7), ("b_a_per_v", 0.3), ("c_a", 0.2)):
            self.assertAlmostEqual(p[key], expected, places=12)
        self.assertLess(p["train_rms_a"], 1e-12)
        self.assertLess(m.fit(f, v, k, 1)["train_rms_a"], m.fit(f, v, k, 0)["train_rms_a"])
        self.assertLess(m.score(f, v, k, p)["forced"]["rms_a"], 1e-12)

    def test_missing_source_and_unstable_scope(self):
        with self.assertRaises(ValueError):
            m.run(Path("/missing-source"))
        self.assertEqual(len(m.fixed()), 9)


@unittest.skipUnless(
    os.getenv("OEAL_ZEZULA_EFFECTIVE_SOURCE") and os.getenv("OEAL_ZEZULA_EFFECTIVE_RESULT"),
    "exact private source and result required",
)
@unittest.skipUnless(
    importlib.util.find_spec("matio") and importlib.util.find_spec("scipy"),
    "reviewed decoder/SciPy unavailable",
)
class Actual(unittest.TestCase):
    def test_actual_replay_and_blind_split(self):
        root = Path(os.environ["OEAL_ZEZULA_EFFECTIVE_SOURCE"])
        result = Path(os.environ["OEAL_ZEZULA_EFFECTIVE_RESULT"])
        r = m.run(root)
        self.assertEqual(m.encode(r), result.read_bytes())
        self.assertEqual(json.loads(m.encode(r)), json.loads(result.read_bytes()))
        self.assertEqual(r["frozen_selected"]["lag"], 1)
        self.assertLess(r["train_delay_difference_percent"], 1.0)
        self.assertEqual(r["compiled"]["probes"], 288)
        self.assertLess(r["compiled"]["max_error_a"], 1e-10)
        train, *hold = r["windows"]
        self.assertEqual((train["run"], train["split"]), ("flt", "train"))
        self.assertEqual(len(hold), 8)
        self.assertTrue(all(w["split"] == "holdout" for w in hold))
        for w in hold:
            if w["run"] == "flt":
                self.assertTrue(
                    w["last_k"] + 1 < train["first_k"] - 1 or w["first_k"] - 1 > train["last_k"] + 1
                )
        self.assertTrue(
            all(
                not r[x]
                for x in (
                    "physical_rsc_identified",
                    "terminal_voltage_measured",
                    "original_algorithm_acceptance",
                    "hardware_acceptance",
                )
            )
        )
        for w in hold:
            selected = w["scores"]["selected_affine"]["one_step"]["rms_a"]
            persistence = w["scores"]["persistence"]["one_step"]["rms_a"]
            if w["relative_bounds_s"][0] in (0.3, 2.3):
                self.assertGreater(selected, persistence)
            if w["relative_bounds_s"][0] == 7.05:
                self.assertLess(selected, persistence)

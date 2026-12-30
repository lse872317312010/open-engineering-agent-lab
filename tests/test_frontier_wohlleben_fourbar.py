"""Four-bar signed register decode, data identity and independent holdout."""

import os
import tempfile
import unittest
from pathlib import Path

import numpy as np

from benchmarks import frontier_wohlleben_fourbar as b


class WohllebenTests(unittest.TestCase):
    def test_wrong_source_before_computation(self):
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaisesRegex(ValueError, "wrong Wohlleben source identity"):
                b.run(Path(d))

    def test_signed_register_cases(self):
        raw = np.array([0.0, 2.69, -2.69, 176289.15625, 176251.5])
        got, changed = b.signed_current(raw)
        np.testing.assert_allclose(got, [0, 2.69, -2.69, -2.69, -40.35], atol=1e-12)
        np.testing.assert_array_equal(changed, [False, False, False, True, True])
        with self.assertRaisesRegex(ValueError, "not a register count"):
            b.signed_current([2.8])
        with self.assertRaisesRegex(ValueError, "outside signed/unsigned"):
            b.signed_current([65536 * 2.69])
        with self.assertRaisesRegex(ValueError, "outside XH430"):
            b.signed_current([649 * 2.69])


@unittest.skipUnless(os.getenv("OEAL_WOHLLEBEN_ROOT"), "actual exact local assets required")
class WohllebenActual(unittest.TestCase):
    def test_actual_measured_and_compiler(self):
        r = b.run(Path(os.environ["OEAL_WOHLLEBEN_ROOT"]).resolve())
        self.assertEqual(r["source_rows"], 149963)
        self.assertEqual(r["signed_wraps"], 19)
        self.assertEqual(len(r["assets"]), 14)
        self.assertEqual(len(r["source_metrics"]), 12)
        self.assertEqual(len(r["results"]), 108)
        self.assertFalse(r["original_model_recovered"])
        self.assertFalse(r["original_closed_loop_acceptance"])
        self.assertFalse(r["independent_hardware_acceptance"])
        self.assertTrue(
            all(x["schedule"]["beyond_count"] == 0 for x in r["source_metrics"].values())
        )
        self.assertTrue(
            all(x["schedule"]["max_goal_diff_mA"] < 0.011 for x in r["source_metrics"].values())
        )
        self.assertEqual(sum(p["probes"] for p in r["compiler_probes"]), 1996)
        self.assertLess(max(p["max_accel_abs"] for p in r["compiler_probes"]), 1e-12)
        self.assertTrue(
            all(x["accepted"] + x["out_of_domain"] == x["windows"] for x in r["results"])
        )
        d = {
            (x["port"], x["branch"]): x
            for x in r["results"]
            if x["train"] == "Stair_0" and x["test"] == "Sine_0" and x["horizon"] == 100
        }
        self.assertLess(d["signed", "continuous"]["rmse"][0], 1.0)
        self.assertGreater(d["raw", "continuous"]["rmse"][0], 4.9)
        self.assertLess(d["goal", "continuous"]["rmse"][0], d["signed", "continuous"]["rmse"][0])

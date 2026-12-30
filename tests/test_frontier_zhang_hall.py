"""Exact-bound source, independent transform and negative regression tests."""

import importlib.util
import os
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np

from benchmarks import frontier_zhang_hall as mdl


class HallUnit(unittest.TestCase):
    def test_wrong_source_before_decoder(self):
        with self.assertRaisesRegex(ValueError, "exact Zhang"):
            mdl.figure23("missing")
        with patch.object(mdl, "TEXT", mdl.TEXT + "changed"):
            with self.assertRaisesRegex(ValueError, "source note hash"):
                mdl.compile_inverse()

    def test_phasor_native_and_phase_gain_guard(self):
        t, a, b = mdl.signals(-7.5, 25, 1200, "ideal", 200)
        t0, a0, b0 = mdl.signals(0, 0, 1200, "ideal", 200)
        x = mdl.extract(t, a)
        y = mdl.extract(t, b)
        x0 = mdl.extract(t0, a0)
        y0 = mdl.extract(t0, b0)
        self.assertEqual(x[2], 3)
        self.assertAlmostEqual(abs(x[0] - x[1]), 0, places=12)
        model = mdl.compile_inverse()
        estimates, error = mdl.inverse(x[0], y[0], x0[0], y0[0], mdl.K, model)
        np.testing.assert_allclose(estimates, [-7.5, 25, -7.5], atol=1e-10)
        self.assertLess(error, 1e-10)
        with self.assertRaises(ValueError):
            mdl.inverse(x[0], y[0], x0[0], y0[0], 0.0, model)
        with self.assertRaises(ValueError):
            mdl.inverse(0j, y[0], x0[0], y0[0], mdl.K, model)
        with self.assertRaises(ValueError):
            mdl.extract(t, a * np.nan)

    def test_short_window_rank(self):
        t, a, _ = mdl.signals(0, 12.5, 0, "sensor_unbalanced", 100)
        _, ref, rank, cond = mdl.extract(t, a)
        self.assertEqual(rank, 1)
        self.assertIsNone(ref)
        self.assertIsNone(cond)
        t, a, _ = mdl.signals(0, 12.5, 12, "sensor_unbalanced", 100)
        _, ref, rank, cond = mdl.extract(t, a)
        self.assertEqual(rank, 3)
        self.assertIsNotNone(ref)
        self.assertGreater(cond, 10000)


@unittest.skipUnless(
    os.getenv("OEAL_ZHANG_HALL_PDF") and importlib.util.find_spec("fitz"),
    "exact source and optional PDF vector decoder required",
)
class HallActual(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.r = mdl.replay(Path(os.environ["OEAL_ZHANG_HALL_PDF"]).resolve())

    def test_actual_source_markers(self):
        r = self.r
        f = r["figure23"]
        self.assertEqual(len(f["markers"]), 12)
        self.assertEqual(f["above360_entire_aperture_above5"], [480])
        self.assertAlmostEqual(f["markers"][0]["center_percent"], 9.857294475, places=6)
        self.assertAlmostEqual(f["markers"][5]["center_percent"], 5.355106616, places=6)
        self.assertGreater(f["markers"][5]["aperture_percent"][0], 5)
        self.assertFalse(r["original_raw_data"])
        self.assertFalse(r["original_closed_loop_acceptance"])
        self.assertFalse(r["independent_hardware_acceptance"])

    def test_actual_native_extents_and_negative(self):
        r = self.r
        cases = {c["variant"]: c for c in r["cases"]}
        self.assertEqual(r["native_fixed_angle_samples"], 55400)
        self.assertEqual(r["compiler_probes"], 264)
        self.assertLess(r["independent_inverse_max_A"], 1e-11)
        self.assertLess(r["independent_phasor_comparison_max_A"], 1e-10)
        self.assertAlmostEqual(r["source_calibration"]["independent_ideal_k"], mdl.K, places=12)
        self.assertFalse(r["source_calibration"]["actual_calibration_data"])
        self.assertLess(max(cases["ideal"]["synchronous_max_A"]), 1e-10)
        self.assertGreater(cases["saturation_shared"]["synchronous_rmse_A"][0], 5)
        self.assertLess(cases["saturation_shared"]["synchronous_rmse_A"][2], 1e-10)
        self.assertGreater(cases["saturation_unequal"]["synchronous_rmse_A"][2], 3)
        self.assertGreater(cases["phase_drift"]["synchronous_rmse_A"][1], 2)
        self.assertEqual(r["short_window"][0]["temporal_rank"], 1)
        self.assertIsNone(r["short_window"][0]["independent_ls_q_error_A"])
        self.assertGreater(r["short_window"][1]["temporal_condition"], 10000)


if __name__ == "__main__":
    unittest.main()

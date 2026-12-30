"""Teler source pin, causal speed, generated equations and actual negative gates."""

import importlib.util
import os
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np

from benchmarks import frontier_teler_current_estimators as mdl


class TelerUnit(unittest.TestCase):
    def test_wrong_identity_before_decoder(self):
        with self.assertRaisesRegex(ValueError, "exact Teler"):
            mdl.source_figures("missing")
        with patch.object(mdl, "TEXT", mdl.TEXT + "altered"):
            with self.assertRaisesRegex(ValueError, "source note hash"):
                mdl.compile_blocks(0.0001)

    def test_causal_sg_and_domain(self):
        h = 0.0001
        t = np.arange(-6, 1) * h
        theta = 0.2 + 100 * t + 30 * t * t
        self.assertAlmostEqual(mdl.sg(theta, h), 100 - 180 * h, places=10)
        with self.assertRaises(ValueError):
            mdl.sg(theta[:-1], h)
        with self.assertRaises(ValueError):
            mdl.sg(theta, 0.0)
        with self.assertRaises(ValueError):
            mdl.magnetic(np.array([100.0, 100.0]), 0.0, "extended")

    def test_independent_native_and_generated(self):
        true, u, e, linear, jac, angle = mdl.true_trace(0.0001, 150, "linear", n=20)
        self.assertLess(e, 1e-9)
        self.assertLess(linear, 1e-10)
        self.assertLess(jac, 1e-10)
        self.assertLess(angle, 1e-10)
        x = true[10]
        h = 0.0001
        th, wm = mdl.motion(10 * h, 150)
        y, *_ = mdl.lagged(x, true[9], u[10], th, wm, h, "linear")
        w = mdl.P * wm
        d = x[0] + h * (u[10, 0] - mdl.R * x[0] + w * mdl.L * x[1]) / mdl.L
        q = x[1] + h * (u[10, 1] - mdl.R * x[1] - w * (mdl.L * d + mdl.PSI)) / mdl.L
        np.testing.assert_allclose(y, [d, q], atol=1e-13)
        self.assertIsNotNone(mdl.compile_blocks(h))


@unittest.skipUnless(
    os.getenv("OEAL_TELER_PDF") and importlib.util.find_spec("fitz"),
    "exact source and optional PDF raster decoder required",
)
class TelerActual(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.r = mdl.replay(Path(os.environ["OEAL_TELER_PDF"]).resolve())

    def test_actual_source_bars(self):
        f = self.r["source_figures"]
        self.assertEqual(len(f["rows"]), 150)
        self.assertEqual(len(f["summary"]), 6)
        self.assertEqual(sum(sum(a["within_display"]) for a in f["summary"]), 36)
        bar = next(
            x
            for x in f["rows"]
            if x["scenario"] == "CSCL"
            and x["method"] == "LUTE"
            and x["speed_percent"] == x["torque_percent"] == 100
        )
        self.assertAlmostEqual(bar["center_A"], 3.6666666667, places=8)
        self.assertLess(bar["aperture_A"][0], 3.668)
        self.assertGreater(bar["aperture_A"][1], 3.668)
        self.assertFalse(self.r["source_original_logs"])
        self.assertFalse(self.r["source_original_lut"])

    def test_native_condition_negative(self):
        r = self.r
        self.assertEqual(r["native_unique_periods"], 4000)
        self.assertEqual(r["generated_probes"], 960)
        self.assertLess(r["independent_flux_reference_max_A"], 1e-7)
        self.assertLess(r["independent_current_jacobian_max_H"], 1e-10)
        self.assertLess(r["independent_angle_derivative_max_Wb_per_rad"], 1e-10)
        self.assertLess(r["generated_current_max_A"], 1e-12)
        self.assertLess(r["generated_sg_max_rad_s"], 1e-10)
        self.assertEqual(len(r["cases"]), 56)
        self.assertEqual(sum(c["ticks"] for c in r["cases"]), 25835)
        self.assertEqual(sum(c["rejected"] for c in r["cases"]), 6)
        b = {
            c["method"]: c
            for c in r["cases"]
            if c["rpm"] == 1500 and c["period_s"] == 0.0005 and c["source_kind"] == "extended"
        }
        self.assertLess(b["elute"]["vector_rmse_A"], 0.04)
        self.assertGreater(b["vcs"]["vector_rmse_A"], 0.5)
        self.assertGreater(b["elute_electrical_theta"]["vector_rmse_A"], 0.3)
        self.assertGreater(b["elute_sg"]["vector_rmse_A"], 0.1)
        self.assertTrue(b["jacobian"]["rejected"])
        self.assertEqual(b["jacobian"]["ticks"], 142)
        self.assertTrue(b["elute_wrapped_sg"]["rejected"])
        self.assertEqual(b["elute_wrapped_sg"]["ticks"], 68)
        self.assertFalse(r["original_closed_loop_acceptance"])
        self.assertFalse(r["independent_hardware_acceptance"])
        for a in r["timing"]:
            self.assertAlmostEqual(a["source_sg_rad_s"], a["actual_center_rad_s"], places=10)
            self.assertGreater(a["endpoint_noise_gain_per_s"] / a["sg_noise_gain_per_s"], 3.6)


if __name__ == "__main__":
    unittest.main()

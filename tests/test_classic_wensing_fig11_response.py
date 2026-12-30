import importlib.util
import math
import os
import tempfile
import unittest
from pathlib import Path

import numpy as np

from benchmarks import classic_wensing_fig11_response as m

SOURCE = os.environ.get("OEAL_WENSING_PDF")
HAS_FITZ = importlib.util.find_spec("fitz") is not None


class WensingResponseTest(unittest.TestCase):
    def test_analytic_native_and_invalid_parameters(self):
        z, wn, wd, mp = m.step_parameters(151.67, 25.25, 15.13)
        self.assertAlmostEqual(m.analytic(0.02525, 0.01513, z, wn, wd), 151.67, places=9)
        self.assertAlmostEqual(
            m.analytic(0.01513 + 2 * math.pi / wd, 0.01513, z, wn, wd), 100 * (1 - mp**2), places=9
        )
        # Exact simple single-mode fixture for native RK4 identity in minimal Python.
        # These are not source display samples.
        proof = m.response_fit(np.array([[29.0, 150.0], [43.0, 75.0], [57.0, 112.5]]), 15.0)
        self.assertLess(proof["independent_analytic_error_N"], 1e-5)
        self.assertFalse(proof["trough_comparison"]["outside_display_1ms_2N"])
        self.assertFalse(proof["second_peak_comparison"]["outside_display_1ms_2N"])
        a = np.array([[10.0, 0.0], [15.0, 0.0], [16.0, 50.0], [17.0, 100.0]])
        self.assertAlmostEqual(m.crossing(a, 50), 16.0)
        with self.assertRaises(ValueError):
            m.crossing(a, 200.0)
        with self.assertRaises(ValueError):
            m.step_parameters(90, 25.0, 15.0)
        with self.assertRaises(ValueError):
            m.step_parameters(150, 10.0, 15.0)

    @unittest.skipUnless(SOURCE and HAS_FITZ, "exact local PDF and optional PyMuPDF required")
    def test_exact_source_holdout(self):
        r = m.build(SOURCE)
        self.assertEqual(
            r["source_table"]["estimated_motor"]["threshold_overlap"],
            {"5_95": False, "10_90": False, "15_85": True, "20_80": True},
        )
        self.assertEqual(
            r["source_table"]["external_force"]["threshold_overlap"],
            {"5_95": False, "10_90": False, "15_85": False, "20_80": True},
        )
        fit = r["conditional_single_mode_fit"]
        self.assertLess(fit["independent_analytic_error_N"], 1e-5)
        self.assertTrue(fit["trough_comparison"]["outside_display_1ms_2N"])
        self.assertTrue(fit["second_peak_comparison"]["outside_display_1ms_2N"])
        s = fit["fit_sensitivity_27_cases"]
        self.assertGreater(s["trough_force_N"][0], fit["observed_later_trough"][1] + 2)
        self.assertLess(s["next_peak_force_N"][1], fit["observed_later_peak"][1] - 2)
        self.assertFalse(r["scientific_acceptance"])
        self.assertFalse(r["hardware_acceptance"])
        self.assertEqual(r, m.build(SOURCE))

    @unittest.skipUnless(SOURCE and HAS_FITZ, "exact local PDF and optional PyMuPDF required")
    def test_source_mutation(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "source.pdf"
            raw = bytearray(Path(SOURCE).read_bytes())
            raw[len(raw) // 2] ^= 1
            p.write_bytes(raw)
            with self.assertRaises(ValueError):
                m.load_paths(p)
            p.unlink()
            p.symlink_to(Path(SOURCE).absolute())
            with self.assertRaises(ValueError):
                m.load_paths(p)

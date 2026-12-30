"""Literal source coefficient tests; no simulated author observer admission."""

import math
import os
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np

from benchmarks import frontier_wang_foqr as wang


class WangPrintedOperator(unittest.TestCase):
    def test_wrong_source_rejected_before_optional_decode(self):
        with patch("builtins.__import__", side_effect=AssertionError("unexpected optional import")):
            with self.assertRaisesRegex(ValueError, "exact publisher Figure11"):
                wang._read_fig11(b"wrong")

    def test_literal_step_reference_and_nonzero_dc(self):
        u = np.ones(800)
        got, _ = wang._compiled_filter(u)
        ref = wang._reference_filter(u)
        np.testing.assert_allclose(got, ref, rtol=0, atol=1e-6)
        self.assertAlmostEqual(float(got[-1]), wang._freq(0).real, places=6)
        self.assertLess(wang._freq(0).real, -8000)
        self.assertLess(max(abs(np.roots(wang.DEN))), 1)
        self.assertGreater(max(abs(np.roots(wang.NUM))), 1)

    def test_current_frequency_and_nyquist(self):
        h = wang._freq(120)
        self.assertAlmostEqual(20 * math.log10(abs(h)), 77.8949231338, places=7)
        for f in (-1, 8001, float("nan"), float("inf")):
            with self.subTest(f=f), self.assertRaises(ValueError):
                wang._freq(f)

    def test_native_port_replay(self):
        for rpm in (300, 600, 2000):
            with self.subTest(rpm=rpm):
                c = wang._native_port(rpm)
                self.assertAlmostEqual(c["sixth_harmonic_hz"], rpm * 0.4)
                self.assertLess(c["native_exact_max_A"], 1e-8)
                self.assertLess(c["compiled_reference_max"], 1e-6)
                self.assertLess(c["filter_tail_fft_relative_error"], 1e-3)

    def test_num_rounding_does_not_establish_hidden_coefficients(self):
        epsilon = 0.0005 * 3 + 0.00005 * 2
        self.assertLess(wang.NUM.sum() - epsilon, 0)
        self.assertGreater(wang.NUM.sum() + epsilon, 0)

    def test_exact_publisher_figure_if_available(self):
        source = os.getenv("OEAL_WANG_FOQR_FIG11")
        if not source:
            self.skipTest("Operator-supplied original Wang Figure11 not configured")
        data = Path(source).read_bytes()
        result = wang.replay(data)
        self.assertEqual(result["native_holds"], 4800)
        rows = result["source_plot_comparisons"]
        self.assertEqual(len(rows), 18)
        self.assertEqual(sum(x["outside_pixel_uncertainty"] for x in rows), 9)
        self.assertAlmostEqual(rows[0]["visible"], 34.21052631578947)
        self.assertAlmostEqual(rows[0]["literal_eq56"], 78.09652289496432)
        self.assertEqual(result["native_closed_loop"], "not_evaluated")
        self.assertEqual(result["hardware_acceptance"], "not_evaluated")


if __name__ == "__main__":
    unittest.main()

"""Bounded source and independent negative evidence checks."""

import os
import tempfile
import unittest
from pathlib import Path

from benchmarks import wu_damped_deadbeat_pll as w

SOURCE = os.environ.get("OEAL_WU_DDCPLL_SOURCE")


class WuMath(unittest.TestCase):
    def test_eq27_sign_and_approximation(self):
        self.assertEqual(w.b_terms(0)["literal_eq27_relative_error"], 0)
        for speed, ratio in ((0.03, 3.6), (0.1, 12.0), (1.0, 122.0)):
            got = w.b_terms(w.W_RATED * speed)
            self.assertGreater(got["neglected_ratio"], ratio)
            self.assertGreater(got["literal_eq27_relative_error"], 1.9)
            self.assertLess(got["independent_quadrature_relative_error"], 1e-12)
            self.assertGreater(got["averaged_eq28_relative_difference"], 0.19)

    def test_pll_boundary(self):
        for damping in (0.0, 0.5, 1.0, 1.05):
            row = w.pll(damping, 500.0)
            self.assertLess(row["eq19_max_error_rad"], 1e-14)
            if damping < 1:
                self.assertLess(abs(row["terminal_error_rad"]), 1e-12)
            else:
                self.assertGreater(abs(row["terminal_error_rad"]), 1e-4)

    def test_compiler_and_native_epochs(self):
        got = w.compiler().step(inputs=dict(y1=0.25, y0=0.0, g=0.25, r0=1.0), state={})
        self.assertEqual(got["outputs"]["y2"], 0.5)
        nominal = w.closed_case(1.0, "average", "nominal", 1)
        wrong = w.closed_case(1.0, "average", "nominal", 0)
        salient = w.closed_case(1.0, "salient", "nominal", 1)
        self.assertLess(nominal["max_ideal_error_a"], 1e-7)
        self.assertGreater(wrong["max_ideal_error_a"], 0.24)
        self.assertGreater(wrong["max_cross_axis_a"], 0.12)
        self.assertGreater(salient["max_ideal_error_a"], 0.10)
        for row in (nominal, wrong, salient):
            self.assertLess(row["independent_defect_a"], 2e-8)
            self.assertLess(row["flux_cancel_defect_a"], 1e-9)
        with self.assertRaisesRegex(ValueError, "outside"):
            w.closed_case(1.01, "average", "nominal", 1)
        with self.assertRaisesRegex(ValueError, "unknown"):
            w.closed_case(0, "average", "nominal", 2)

    def test_source_identity_rejected_before_intake(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "source.pdf"
            path.write_bytes(b"%PDF-bad")
            with self.assertRaisesRegex(ValueError, "identity"):
                w.source(path, Path(tmp))


@unittest.skipUnless(SOURCE, "operator-local exact Wu source pages required")
class WuActual(unittest.TestCase):
    def test_exact_source_and_native(self):
        path = Path(SOURCE)
        r = w.run(path / "source.pdf", path)
        self.assertEqual(r["intake"]["status"], "accepted")
        self.assertEqual(len(r["intake"]["page_sha256"]), 19)
        self.assertFalse(r["scientific_acceptance"])
        self.assertEqual(len(r["native"]), 20)
        self.assertEqual(sum(x["native_hold_intervals"] for x in r["native"]), 2000)
        self.assertEqual(r["math"]["eq32_compiler_max_a"], 0)
        self.assertLess(max(x["independent_defect_a"] for x in r["native"]), 2e-8)
        self.assertEqual(len(r["math"]["pll"]), 8)
        self.assertGreater(
            r["math"]["pll"][1]["peak_error_rad"], r["source"]["figure10_inset_proposed_rad"]
        )

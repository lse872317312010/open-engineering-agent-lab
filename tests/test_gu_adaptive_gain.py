"""Gu source equation, excitation and display guard tests."""

import math
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np

from benchmarks import gu_adaptive_gain as gu


class GuAdaptive(unittest.TestCase):
    def test_literal_dimensions_and_zero_hold(self):
        with self.assertRaisesRegex(ValueError, "dimensions differ"):
            gu.compiled(True)
        model = gu.compiled()
        normal = gu.update(100.0, gu.TS * gu.TRUE * 20, 20.0, 10.0, "normalized")
        out = model.step(
            dict(previous=100.0, ddx=gu.TS * gu.TRUE * 20, du=20.0, k=10.0, ts=gu.TS, sgn=1.0), {}
        )["outputs"]["gain"]
        self.assertAlmostEqual(out, normal)
        self.assertAlmostEqual(
            gu.update(gu.TRUE, gu.TS * gu.TRUE * 20, 20.0, 10.0, "normalized"), gu.TRUE
        )
        self.assertAlmostEqual(
            gu.update(gu.TS * gu.TRUE, gu.TS * gu.TRUE * 20, 20.0, 10.0, "literal"), gu.TS * gu.TRUE
        )
        for branch in ("normalized", "literal", "double_weighted"):
            self.assertEqual(gu.update(10.0, 0.2, 0.0, 10.0, branch), 10.0)
        with self.assertRaises(ValueError):
            gu.update(100.0, 0.1, 1.0, 0.0, "normalized")

    def test_incorrect_pdf_rejected_before_ingest(self):
        with tempfile.TemporaryDirectory() as directory:
            p = Path(directory) / "fake.pdf"
            p.write_bytes(b"%PDF-fake")
            with patch.object(gu, "ingest_source") as intake:
                with self.assertRaisesRegex(ValueError, "exact original"):
                    gu.run(p, p)
                intake.assert_not_called()
            try:
                import PIL  # noqa: F401
            except ImportError:
                return
            with self.assertRaisesRegex(ValueError, "exact reviewed"):
                gu.figure(p)

    def test_unexcited_axis_and_numerical_epoch_mismatch(self):
        try:
            import scipy  # noqa: F401
        except ImportError:
            self.skipTest("optional independent exact reference")
        current, mid, start, parity = gu.simulate("unexcited_q")
        self.assertLess(parity, 3e-11)
        model = gu.compiled()
        aligned = gu.estimate(
            "unexcited_q", current, mid, 100.0, 10.0, "normalized", "midpoint_command", model
        )
        wrong = gu.estimate(
            "unexcited_q", current, start, 100.0, 10.0, "normalized", "start_frame", model
        )
        self.assertEqual(aligned["terminal"][1], 100.0)
        self.assertLess(abs(aligned["terminal"][0] - gu.TRUE), 1.0)
        self.assertGreater(wrong["negative_axis_updates"], 1000)
        self.assertLess(wrong["terminal"][1], 0.0)
        self.assertTrue(math.isfinite(wrong["terminal"][1]))
        self.assertEqual(np.count_nonzero(np.diff(mid[:, 1])), 0)

"""Closed-loop source witness and frozen QRC negative checks."""

import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from benchmarks import zhang_idpcc_qrc as z


class ZhangIDPCC(unittest.TestCase):
    def test_qrc_recurrence_and_zero_speed(self):
        model = z.compiled_qrc()
        a1, a2, b0, b2 = z.coefficients(50.0, "tuned")
        arg = dict(a1=a1, a2=a2, b0=b0, b2=b2, e=1.0, e2=0.2, y1=0.3, y2=0.4)
        y = model.step(arg, {})["outputs"]["y"]
        self.assertAlmostEqual(y, b0 + b2 * 0.2 - a1 * 0.3 - a2 * 0.4)
        rows = z.frequency_audit()
        for r in rows:
            self.assertLess(r["bilinear_max_error"], 3e-7)
            if r["speed_rpm"] == 0:
                self.assertAlmostEqual(r["radius"], 1.0, places=12)
                self.assertAlmostEqual(r["dc_denominator"], 0.0)
                self.assertFalse(r["strict_frozen_radius"])
            else:
                self.assertTrue(r["strict_frozen_radius"])
        _, _, _, _, a, d, *_ = z.GAINS["tuned"]
        self.assertGreater(abs(float(z.fal(2.0, a, d) - z.fal(1.0, a, d) - z.fal(1.0, a, d))), 0.8)

    def test_bad_source_rejected_before_intake(self):
        with tempfile.TemporaryDirectory() as directory:
            p = Path(directory) / "fake.pdf"
            p.write_bytes(b"%PDF-fake")
            with patch.object(z, "ingest_source") as intake:
                with self.assertRaisesRegex(ValueError, "exact original"):
                    z.run(p, p)
                intake.assert_not_called()
            try:
                import PIL  # noqa: F401
            except ImportError:
                return
            with self.assertRaisesRegex(ValueError, "exact reviewed"):
                z.source_audit(p)

    def test_native_nominal_and_mismatch_negative(self):
        try:
            import scipy  # noqa: F401
        except ImportError:
            self.skipTest("optional independent exact reference")
        compiled = z.compiled_qrc()
        nominal = z.native("tuned", "nominal", "ieso_both", True, compiled, 1.0)
        mismatch = z.native("tuned", "common_2l", "ieso_both", True, compiled, 1.0)
        self.assertEqual(nominal["status"], "complete")
        self.assertLess(nominal["current_rmse_a"], 1e-4)
        self.assertEqual(nominal["compiler_max_error"], 0.0)
        self.assertEqual(nominal["voltage_clip_count"], 0)
        self.assertGreater(mismatch["current_rmse_a"], 20.0)
        self.assertGreater(mismatch["command_clip_count"], 1000)
        self.assertGreater(mismatch["voltage_clip_count"], 1000)
        self.assertLess(mismatch["independent_current_error_a"], 4e-10)

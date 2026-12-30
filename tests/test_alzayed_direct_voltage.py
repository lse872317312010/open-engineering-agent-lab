"""Alzayed source formula and fixed-speed actuation negative witnesses."""

import math
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np

from benchmarks import alzayed_direct_voltage as a


class AlzayedDirectVoltage(unittest.TestCase):
    def test_literal_formula_rejection_and_grid(self):
        with self.assertRaisesRegex(ValueError, "dimensions differ"):
            a.compiler(True)
        model = a.compiler()
        w = math.tau * 1800 / 60 * a.P
        i = a.current_for_torque(19.8)
        v = a.voltage(i, w)
        np.testing.assert_allclose(a.inverse(*v, w), i, atol=1e-12)
        self.assertAlmostEqual(np.linalg.norm(i), 29.96785313134, places=9)
        out = model.step(
            dict(
                w=w,
                ld=a.LD,
                lq=a.LQ,
                r=a.R,
                d=float(i[0]),
                q=float(i[1]),
                d0=float(i[0]),
                q0=float(i[1]),
                ts=a.TS,
                flux=a.FLUX,
            ),
            {},
        )["outputs"]
        np.testing.assert_allclose([out["vd"], out["vq"]], v, atol=1e-12)
        grid = a.voltage_grid()
        self.assertEqual(grid["grid_points"], 102051)
        self.assertLess(grid["corrected_expansion_max_error_nm"], 1e-12)
        self.assertGreater(grid["literal_inverse_torque_max_error_nm"], 70.0)
        self.assertGreater(grid["literal_expansion_max_error_nm"], 0.4)
        self.assertLess(grid["no_load_literal_current_a"][0], -50.0)
        self.assertLess(grid["rated_eq7_literal"][1]["printed_torque_nm"], 2.0)

    def test_wrong_source_rejected_before_intake(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "fake.pdf"
            path.write_bytes(b"%PDF-fake")
            with patch.object(a, "ingest_source") as intake:
                with self.assertRaisesRegex(ValueError, "exact original"):
                    a.run(path, path, path)
                intake.assert_not_called()
            try:
                import PIL  # noqa: F401
            except ImportError:
                return
            with self.assertRaisesRegex(ValueError, "exact source"):
                a.read_page(path, a.PAGE11)

    def test_native_hold_and_quadrant_negative(self):
        try:
            import scipy  # noqa: F401
        except ImportError:
            self.skipTest("optional independent exact plant reference")
        model = a.compiler()
        short = a.native(10.0, 10.0, 1, "atan2", model)
        long = a.native(10.0, 10.0, 5, "atan2", model)
        reverse = a.native(-500.0, -10.0, 1, "atan", model)
        self.assertEqual(short["status"], "complete")
        self.assertGreater(short["terminal_torque_nm"], 9.0)
        self.assertGreater(long["clips"], 300)
        self.assertGreater(long["terminal_mtpa_error_a"], 5.0)
        self.assertEqual(reverse["status"], "current_guard")
        self.assertLess(max(r["independent_error_a"] for r in (short, long, reverse)), 1e-8)

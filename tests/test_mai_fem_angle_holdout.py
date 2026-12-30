"""Fast guards and optional exact Mai source-data tests."""

import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np

from benchmarks import mai_fem_angle_holdout as b


class TestMaiFemAngleHoldout(unittest.TestCase):
    def test_rated_guard(self):
        for value in (0, 360):
            b.current_guard(value)
        for value in (-1, 360.1, 620, float("nan"), float("inf")):
            with self.assertRaisesRegex(ValueError, "rated phase-current"):
                b.current_guard(value)

    def test_missing_tampered_data(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            with self.assertRaisesRegex(ValueError, "Missing or linked"):
                b.read_sources(root)
            (root / b.MAT).write_bytes(b"x" * b.SOURCES[b.MAT][0])
            with self.assertRaisesRegex(ValueError, "identity mismatch"):
                b.read_sources(root)
            self.assertFalse((root / "output").exists())

    def test_independent_voltage(self):
        b.verify_native()
        m, _ = b.compile_voltage()
        inputs = {
            "id_a": 2.0,
            "iq_a": 3.0,
            "psi_d": 0.02,
            "psi_q": 0.03,
            "dpsi_d": 0.001,
            "dpsi_q": -0.002,
            "omega_e": 100.0,
        }
        v = m.step(inputs)["outputs"]
        self.assertAlmostEqual(v["ud"], -2.86)
        self.assertAlmostEqual(v["uq"], 1.86)

    def test_angle_basis_holdout(self):
        train = np.arange(0, 60, 2)
        held = np.arange(1, 60, 2)
        self.assertFalse(set(train) & set(held))
        x = b.basis(b.THETA[train])
        coef = np.array([1.0, 3.0, 5.0, 7.0, 9.0])
        calc = np.linalg.lstsq(x, x @ coef, rcond=None)[0]
        np.testing.assert_allclose(calc, coef, atol=1e-12)
        np.testing.assert_allclose(
            b.basis(b.THETA[held]) @ calc, b.basis(b.THETA[held]) @ coef, atol=1e-12
        )

    def test_private_receipt_and_tampering(self):
        with tempfile.TemporaryDirectory() as temp:
            out = Path(temp) / "result"
            with (
                patch.object(b, "read_sources"),
                patch.object(b, "replay", return_value={"scope": "mock"}),
            ):
                b.run("unused", out)
                b.run("unused", out, True)
                (out / "extra").write_text("x")
                with self.assertRaisesRegex(ValueError, "inventory"):
                    b.run("unused", out, True)
                (out / "extra").unlink()
                (out / "result.json").write_text("wrong")
                with self.assertRaisesRegex(ValueError, "Receipt replay mismatch"):
                    b.run("unused", out, True)

    @unittest.skipUnless(os.environ.get("OEAL_MAI_SOURCE_ROOT"), "exact local author maps absent")
    def test_exact_source(self):
        with tempfile.TemporaryDirectory() as temp:
            out = Path(temp) / "result"
            result = b.run(os.environ["OEAL_MAI_SOURCE_ROOT"], out)
            self.assertEqual(result["source_arrays"]["rated_points"], 1297)
            self.assertEqual(result["source_arrays"]["out_of_rated_rejected"], 936)
            self.assertEqual(result["compiled_voltage_points"], 38910)
            self.assertFalse(result["scientific_acceptance"])
            self.assertLess(result["compiler_vs_independent_stationary_inverse_max_V"], 1e-10)
            self.assertGreater(result["zero_current_source_torque_peak_to_peak_Nm"], 3.0)

import hashlib
import os
import tempfile
import unittest
from pathlib import Path

import numpy as np

from benchmarks.classic_wensing_sea_forced import (
    PDF_SHA,
    forced,
    matrices,
    run,
    source_coefficients,
    write_fresh,
)

PDF = os.environ.get("OEAL_WENSING_SEA_PDF")


class WensingSeaForcedTest(unittest.TestCase):
    def test_null_mode_and_source_port(self):
        h, k, j, s, z = matrices(70.0)
        self.assertTrue(np.all(np.linalg.eigvalsh(h) > 0))
        self.assertLess(np.linalg.norm(k @ z), 1e-9)
        self.assertEqual(j @ z, 0)
        self.assertEqual(z @ s, 1)
        self.assertAlmostEqual(source_coefficients(70.0)[-2] / (2 * np.pi), 13.4742074435659)
        with self.assertRaises(ValueError):
            matrices(0)
        good = forced(70.0, "step", 1)
        wrong = forced(70.0, "step", 1, port="spring_output_wrong")
        self.assertLess(good["independent_eq16_max_error_N"], 1e-5)
        self.assertGreater(wrong["independent_eq16_max_error_N"], 20)
        self.assertLess(wrong["energy_balance_max_error_J"], 1e-8)

    def test_output_refusal(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "fresh.json"
            write_fresh(p, {"test": 1})
            pristine = p.read_bytes()
            with self.assertRaises(ValueError):
                write_fresh(p, {})
            q = Path(tmp) / "alias"
            q.symlink_to(p)
            with self.assertRaises(ValueError):
                write_fresh(q, {})
            q.unlink()
            with self.assertRaises(ValueError):
                run(p)
            self.assertEqual(pristine, p.read_bytes())

    @unittest.skipUnless(PDF, "exact local source required")
    def test_actual(self):
        p = Path(PDF).resolve()
        pristine = hashlib.sha256(p.read_bytes()).hexdigest()
        self.assertEqual(pristine, PDF_SHA)
        r = run(p)
        self.assertEqual(len(r["rows"]), 4)
        for row in r["rows"]:
            self.assertLess(row["independent_modal_error_Hz"], 1e-6)
            self.assertLess(row["zero_mode_Kz_norm"], 1e-9)
            self.assertEqual(row["zero_mode_Jz"], 0)
            self.assertEqual(row["zero_mode_input_projection"], 1)
            for coarse, fine in zip(row["runs"][::2], row["runs"][1::2], strict=True):
                self.assertLess(fine["independent_eq16_max_error_N"], 2e-6)
                self.assertLess(
                    fine["independent_eq16_max_error_N"],
                    coarse["independent_eq16_max_error_N"] / 10,
                )
                self.assertLess(fine["energy_balance_max_error_J"], 1e-8)
                self.assertLess(fine["zero_mode_momentum_error_Nm_s"], 1e-9)
                self.assertGreater(fine["max_zero_mode_coordinate_rad"], 0)
        self.assertGreater(r["wrong_spring_output_port"]["independent_eq16_max_error_N"], 20)
        self.assertLess(r["negative_motor_torque"]["independent_eq16_max_error_N"], 1e-6)
        self.assertGreater(abs(r["computed_rigid_frequency_Hz"] - 79.7), 0.1)
        self.assertFalse(r["scientific_acceptance"])
        self.assertFalse(r["hardware_acceptance"])
        self.assertEqual(hashlib.sha256(p.read_bytes()).hexdigest(), pristine)

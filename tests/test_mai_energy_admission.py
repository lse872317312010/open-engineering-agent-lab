"""Exact source and analytic independent energy-port negative tests."""

import math
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np

from benchmarks import mai_energy_admission as b


class TestMaiEnergyAdmission(unittest.TestCase):
    def test_polar_chord_conservative_and_nonreciprocal_negative(self):
        gamma = np.linspace(-0.2, 0.2, 5)
        radii = np.array([0.0, 1.0, 2.0])
        er = np.column_stack([-np.sin(gamma), np.cos(gamma)])
        cur = er[:, None, :] * radii[None, :, None]
        inductance = np.array([[3.0, 0.2], [0.2, 2.0]])
        lam = (cur @ inductance.T + np.array([0.3, 0.7]))[:, :, None, :]
        self.assertLess(float(np.max(abs(b.current_loops(lam, cur)))), 1e-12)
        bad = (cur @ (inductance + np.array([[0.0, 1.0], [-1.0, 0.0]])).T)[:, :, None, :]
        self.assertGreater(float(np.max(abs(b.current_loops(bad, cur)))), 0.1)

    def test_cycle_energy_sign_and_pole_conversion(self):
        theta = np.linspace(0, math.tau, 61)
        cur = np.array([3.0, 7.0])
        psi = np.column_stack([0.02 + 0.003 * np.cos(6 * theta), 0.01 + 0.002 * np.sin(6 * theta)])
        dpsi = np.column_stack([-0.018 * np.sin(6 * theta), 0.012 * np.cos(6 * theta)])
        co = psi @ cur
        inc = b.torque_increment(psi[:, 0], psi[:, 1], cur[0], cur[1], dpsi @ cur)
        res, _, _ = b.cycle_balance(psi, cur, inc, co, theta)
        self.assertLess(abs(float(res)), 1e-12)
        bad, _, _ = b.cycle_balance(psi, cur, -inc, co, theta)
        self.assertGreater(abs(float(bad)), 0.1)
        wrong_pole, _, _ = b.cycle_balance(psi, cur, inc / b.P, co, theta)
        self.assertGreater(abs(float(wrong_pole)), 0.1)
        # Nonperiodic seam is not corrected. Analytic linear coenergy and flux
        # change on terminal sample, while physical incremental torque is unchanged.
        changed = co.copy()
        changed[-1] += 0.01
        seam, _, _ = b.cycle_balance(psi, cur, inc, changed, theta)
        self.assertAlmostEqual(float(seam), b.SCALE * 0.01, places=12)

    def test_actual_adapter_pins(self):
        b.verify_native()
        self.assertFalse(set(b.TRAIN) & set(b.HELD))

    def test_publication_tamper(self):
        with tempfile.TemporaryDirectory() as temp:
            out = Path(temp) / "result"
            with (
                patch.object(b.mai, "read_sources"),
                patch.object(b, "replay", return_value={"admitted": False}),
            ):
                b.run("unused", out)
                b.run("unused", out, True)
                (out / "result.json").write_text("wrong")
                with self.assertRaisesRegex(ValueError, "Receipt replay mismatch"):
                    b.run("unused", out, True)

    @unittest.skipUnless(os.environ.get("OEAL_MAI_SOURCE_ROOT"), "exact local author data absent")
    def test_exact_data_gate(self):
        with tempfile.TemporaryDirectory() as temp:
            out = Path(temp) / "result"
            result = b.run(os.environ["OEAL_MAI_SOURCE_ROOT"], out)
            self.assertFalse(result["angle_dependent_energy_model_admitted"])
            self.assertFalse(result["raw_data_proven_nonconservative"])
            self.assertEqual(result["unique_rated_AP"], 1297)
            self.assertEqual(result["current_loop_count"], 79056)
            self.assertEqual(result["local_jacobian_count"], 74725)
            self.assertEqual(result["symmetric_part_nonpositive_count"], 0)
            self.assertGreater(result["raw_torque_endpoint_max_Nm"], 0.46)
            self.assertAlmostEqual(
                result["zero_current_gauge_cycle_mechanical_work_J"],
                -0.009801367970883868,
                places=10,
            )
            self.assertLess(
                result["fixed_current_cycle_diagnostics"]["simpson_radial"][
                    "cycle_port_residual_J"
                ]["rms"],
                0.024,
            )

"""Verify the bias sign and keep the holdout projection out of train-based predictions."""

import sys
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parents[1] / "benchmarks"))
from p8_baldor_identification_bias import analyse  # noqa: E402


class BaldorIdentificationBiasTest(unittest.TestCase):
    def test_real_resistance_and_constant_voltage_are_estimated_on_train_only(self):
        current = np.array([1j, 1 + 2j, -2 + 3j, 1 + 4j, 3 + 2j, -1 + 2j])
        fem = 0.5 + 0.02 * current
        omega = 100.0
        bias = (2 - 3j) - 0.4 * current
        groups = {"train": np.array([0, 1]), "validation": np.array([2, 3]),
                  "holdout": np.array([4, 5])}
        bias[groups["holdout"]] += 8 + 1j * (current[groups["holdout"]] - (1 + 2j))
        measured = fem + bias / (1j * omega)

        results, predictions, floor = analyse(
            current, measured, fem, groups, omega, {"rmse": 0.01, "max": 0.05}
        )

        full = "resistance_and_voltage_offset"
        coefficients = results[full]["train_coefficients"]
        self.assertAlmostEqual(coefficients["delta_resistance_ohm"], 0.4)
        self.assertAlmostEqual(coefficients["delta_voltage_d_v"], 2.0)
        self.assertAlmostEqual(coefficients["delta_voltage_q_v"], -3.0)
        np.testing.assert_allclose(predictions[full][2:4], measured[2:4])
        self.assertAlmostEqual(results[full]["error_wb"]["holdout"]["rmse"], np.sqrt(68) / omega)
        self.assertAlmostEqual(floor, 2.0 / omega)
        self.assertEqual(results[full]["holdout_budget_checks"], {"rmse": False, "max": False})

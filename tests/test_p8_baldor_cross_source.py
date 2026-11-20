"""Check the source diagnostics on a small analytically solvable grid."""

import sys
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parents[1] / "benchmarks"))
from p8_baldor_cross_source import diagnose_source_difference  # noqa: E402


class BaldorSourceDiagnosticsTest(unittest.TestCase):
    def test_angle_bound_reflection_and_origin_offset(self):
        current = np.array([1j, 0j, -1j])
        measured = np.array([4 + 1j, 3, 4 - 1j])
        sampled = np.array([[1 + 1j, 3 + 1j], [1, 1], [2 - 1j, 4 - 1j]])
        result = diagnose_source_difference(
            current, measured, sampled, np.array([0.0, np.pi / 6]), np.ones(3, dtype=bool), 2.0
        )
        self.assertAlmostEqual(result["rotor_angle"]["best_fixed_angle_deg"], 30)
        bound = result["rotor_angle"]["any_convex_weighting_error_lower_bound"]
        self.assertAlmostEqual(bound["rmse_wb"], np.sqrt(5 / 3))
        self.assertAlmostEqual(bound["max_pu"], 1.0)
        reflection = result["q_reflection"]
        self.assertEqual(reflection["measurement_max_symmetry_error_wb"], 0)
        self.assertAlmostEqual(reflection["symmetric_fem_vs_measurement"]["rmse_wb"],
                               np.sqrt(8.5 / 3))
        offset = result["zero_current_d_offset"]
        self.assertEqual(offset["rated_nonzero_points"], 2)
        self.assertEqual(offset["applied_d_axis_offset_wb"], 2)
        self.assertAlmostEqual(offset["original_errors"]["rmse_wb"], np.sqrt(2.5))
        self.assertAlmostEqual(offset["offset_errors"]["rmse_wb"], np.sqrt(0.5))

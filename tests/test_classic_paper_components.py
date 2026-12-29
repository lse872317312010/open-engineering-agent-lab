"""Quick source-bound regression, not a full author experiment."""

import unittest

from benchmarks.classic_paper_components import (
    check_components,
    lugre_features,
    thermal_features,
)


class TestClassicPaperComponents(unittest.TestCase):
    def test_independent_finite_checks(self):
        receipt = check_components()
        self.assertEqual(receipt["scientific_validation"], "not_evaluated")

    def test_invalid_nonlinear_inputs(self):
        for v in (float("nan"), 0.51):
            with self.assertRaises(ValueError):
                lugre_features(v)
        for speed, coolant in ((-0.01, 0.0), (1.01, 0.0), (0.5, 152.0)):
            with self.assertRaises(ValueError):
                thermal_features(speed, coolant)

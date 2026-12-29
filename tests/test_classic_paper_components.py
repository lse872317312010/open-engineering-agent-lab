"""Quick source-bound regression, not a full author experiment."""

import unittest

from benchmarks.classic_paper_components import (
    check_components,
    gao_features,
    lugre_features,
    thermal_features,
    wensing_features,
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

    def test_invalid_mechanical_inputs(self):
        for values in ((101, 25, 0), (0, 13, 0), (0, 41, 0),
                       (0, 25, 481), (float("nan"), 25, 0)):
            with self.assertRaises(ValueError):
                gao_features(*values)
        for values in ((32, 3, 0, .1, 1e6, 70), (32, 3, .01, 0, 1e6, 70),
                       (32, 3, .01, .1, 1e6, float("nan"))):
            with self.assertRaises(ValueError):
                wensing_features(*values)

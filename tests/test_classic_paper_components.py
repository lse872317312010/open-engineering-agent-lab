"""Quick source-bound regression, not a full author experiment."""

import unittest

from benchmarks.classic_paper_components import (
    check_components,
    colgate_features,
    gao_features,
    letien_features,
    lugre_features,
    load,
    kircanski_law_features,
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

    def test_invalid_observer_inputs(self):
        for values in ((3, 0, 0, 0), (1, 2.1, 0, 0), (1, 0, 201, 0),
                       (1, 0, 0, float("nan")), (1, 0, 0, 0, 1e-4)):
            with self.assertRaises(ValueError):
                letien_features(*values)

    def test_invalid_wall_inputs(self):
        for values in ((2,1,0,.22), (0,0,0,.22), (0,1,2,.22),
                       (0,1,0,0), (float("nan"),1,0,.22)):
            with self.assertRaises(ValueError):
                colgate_features(*values)


    def test_new_components_reject_invalid_ports(self):
        for name, inputs, states in (
            ("deluca", {"p_scaled": float("nan"),"tau": 0.}, {"z": 0.}),
            ("deluca", {"p_scaled": 1.}, {"z": 0.}),
            ("han_eso", {"y": 1.,"acc": float("inf")}, {"z1": 0.,"z2": 0.,"z3": 0.}),
            ("han_eso", {"y": 1.,"acc": 0.}, {"z1": 0.,"z2": 0.}),
        ):
            with self.assertRaises(ValueError):
                load(name).step(inputs,states)


    def test_gao_bandwidth_missing_invalid_input(self):
        for inputs in ({"r":1.}, {"r":1.,"y":float("nan")}):
            with self.assertRaises(ValueError):
                load("gao_bandwidth").step(inputs,dict(z1=0.,z2=0.,z3=0.))


    def test_kircanski_restrained_rejects_unknown_stiction_and_scale(self):
        for args in ((.006,.1),(0.,0.),(float("nan"),.1),(0.,float("inf"))):
            with self.assertRaises(ValueError):
                kircanski_law_features(*args)

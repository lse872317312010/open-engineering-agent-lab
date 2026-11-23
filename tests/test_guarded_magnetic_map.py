"""Verify domain rejection before evaluating an upstream magnetic map."""
import importlib.util
import unittest
from pathlib import Path

import numpy as np

spec = importlib.util.spec_from_file_location(
    "guarded_magnetic_map", Path(__file__).parents[1] / "benchmarks/guarded_magnetic_map.py"
)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


class GuardedMapTest(unittest.TestCase):
    def test_in_domain_values_are_passed_unchanged(self):
        calls = []
        def upstream(x):
            calls.append(x)
            return np.asarray(x) * 2
        guard = module.GuardedMagneticMap(upstream, lambda x: np.abs(x) <= 1)
        np.testing.assert_array_equal(guard(np.array([0j, 1j])), [0j, 2j])
        self.assertEqual(guard.evaluations, 1)
        self.assertEqual(len(calls), 1)

    def test_rejects_all_inputs_when_any_point_is_outside(self):
        calls = []
        guard = module.GuardedMagneticMap(lambda x: calls.append(x), lambda x: np.abs(x) <= 1)
        with self.assertRaises(module.MagneticDomainError):
            guard(np.array([0j, 1.1j]))
        with self.assertRaises(module.MagneticDomainError):
            guard(complex(float("nan"), 0))
        self.assertEqual(calls, [])
        self.assertEqual(guard.rejected, 2)
        self.assertEqual(guard.first_rejection["dq"], [0, 1.1])
        self.assertEqual(guard.first_rejection["operation"], "value")

    def test_rejects_bad_domain_shape_and_nonfinite_outputs(self):
        bad_shape = module.GuardedMagneticMap(lambda x: x, lambda x: True)
        with self.assertRaises(ValueError):
            bad_shape(np.array([0j, 1j]))
        bad_result = module.GuardedMagneticMap(lambda x: complex(float("inf"), 0), lambda x: True)
        with self.assertRaises(ValueError):
            bad_result(0j)

    def test_guarded_jacobian_preserves_upstream_derivatives(self):
        class Map:
            def __call__(self, dq):
                return dq

            def jacobian(self, dq):
                return np.broadcast_to(np.eye(2), np.shape(dq) + (2, 2))

        guard = module.GuardedMagneticMap(Map(), lambda x: np.abs(x) <= 1)
        np.testing.assert_array_equal(guard.jacobian(0j), np.eye(2))
        with self.assertRaises(module.MagneticDomainError):
            guard.jacobian(2j)
        self.assertEqual(guard.jacobian_evaluations, 1)
        without_jacobian = module.GuardedMagneticMap(lambda x: x, lambda x: True)
        self.assertFalse(hasattr(without_jacobian, "jacobian"))

    def test_scalar_domain_and_value_contract_matches_zero_dimensional_input(self):
        guard = module.GuardedMagneticMap(lambda x: x, lambda x: np.asarray(np.abs(x) <= 1))
        for value in (0.2, 0.2j, np.float64(0.2), np.complex128(0.2j), np.array(0.2j)):
            with self.subTest(value=value):
                self.assertIs(guard(value), value)
        for invalid in (1.2j, np.complex128(1.2j), complex(0, float("inf")), True):
            with self.subTest(invalid=invalid), self.assertRaises(module.MagneticDomainError):
                guard(invalid)
        self.assertEqual(guard.evaluations, 5)
        self.assertEqual(guard.rejected, 4)
        self.assertEqual(guard.first_rejection["dq"], [0, 1.2])
        with self.assertRaisesRegex(ValueError, "matching boolean shape"):
            module.GuardedMagneticMap(lambda x: x, lambda x: np.array([True]))(0j)
        with self.assertRaisesRegex(ValueError, "nonfinite values"):
            module.GuardedMagneticMap(lambda x: np.complex128(np.inf), lambda x: True)(0j)

    def test_scalar_and_array_hull_predicates_match_at_facets(self):
        hull = module.TrainingHull(np.array([-1 - 0.3j, 1 - 0.3j, 0.4 + 1j, -1 + 0.6j]))
        normals, offsets = hull.equations[:, :2], hull.equations[:, 2]
        near = hull.tolerance - offsets
        distances = np.array([np.nextafter(near, -np.inf), near, np.nextafter(near, np.inf)])
        xy = distances[..., None] * normals
        expected = np.all(xy @ normals.T + offsets <= hull.tolerance, axis=-1)
        dq = xy[..., 0] + 1j * xy[..., 1]
        np.testing.assert_array_equal(hull.contains(dq), expected)
        for value in dq.flat:
            coords = np.array([value.real, value.imag])
            scalar_expected = np.all(coords @ normals.T + offsets <= hull.tolerance)
            self.assertEqual(hull.contains(value), scalar_expected)

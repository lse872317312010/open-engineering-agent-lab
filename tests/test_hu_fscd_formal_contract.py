from unittest import TestCase

import numpy as np

from benchmarks.reproduce_hu_fscd import Case, K, paper_loop, paper_normalizer, simulate


class AlgebraFixture(Case):
    def matrices(self):
        # Test the numerator, not the motor model. zI-G is invertible on our test grid.
        return 0.51 - 0.17j, 2 + 3j, -1 + 4j


class SingularFixture(AlgebraFixture):
    def matrices(self):
        g, p1, _ = super().matrices()
        return g, p1, -p1


class HuFormalContractTests(TestCase):
    def test_actual_loop_matches_exact_fixture_for_both_branches(self):
        case = AlgebraFixture(0.3, 0.0008, 500, 200e-6, 4, 2)
        angles = np.array([np.pi / 3, np.pi / 2, -np.pi / 2, 3 * np.pi / 4])
        freqs = angles / (2 * np.pi * case.ts)
        z = np.exp(1j * angles)
        t = 1 / z
        # Independent integer outputs from the Lean fixture, not paper_parts/dq.
        for dual, (c0, c1, c2) in ((False, (13, 20, 17)), (True, (26, 24, 0))):
            with self.subTest(dual=dual):
                scalar = K * (c0 + c1 * t + c2 * t**2) / (50 * (z - 1))
                expected = scalar[:, None, None] * np.eye(2)
                np.testing.assert_allclose(paper_loop(case, freqs, dual), expected, atol=1e-13)

    def test_singular_normalizer_rejected_at_both_entry_points(self):
        case = SingularFixture(0.3, 0.0008, 500, 200e-6, 4, 2)
        for dual in (False, True):
            with self.subTest(dual=dual), self.assertRaisesRegex(ValueError, "finite positive det"):
                paper_loop(case, [1250.0], dual)
        actual = Case(0.3, 0.0008, 500, 200e-6, 4, 2)
        with self.assertRaisesRegex(ValueError, "finite positive det"):
            simulate(case, actual, "hu_dual", 1000.0)

    def test_numeric_normalizer_rejects_nonfinite_or_underflowed_values(self):
        for value in (complex("nan"), complex("inf"), complex(1e200), complex(1e-200)):
            with self.subTest(value=value):
                with self.assertRaisesRegex(ValueError, "finite positive det"):
                    paper_normalizer(value, 0j)
        self.assertAlmostEqual(paper_normalizer(2 + 3j, -1 + 4j), 50.0)

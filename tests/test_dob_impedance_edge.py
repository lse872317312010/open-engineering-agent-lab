"""Exact timing and observability negative controls for the conditional edge."""

from unittest import TestCase

import numpy as np

from benchmarks import dob_impedance_edge as dob


class ImpedanceEdgeTests(TestCase):
    def test_external_step_and_same_port_ambiguity(self):
        _, external = dob.toy("external")
        _, internal = dob.toy("internal")
        np.testing.assert_array_equal(external[:, 1], internal[:, 1])
        self.assertAlmostEqual(external[-1, 0], 0.05)
        self.assertAlmostEqual(external[-1, 1], 0.01)
        self.assertAlmostEqual(external[-1, 2], 0.05)
        self.assertAlmostEqual(external[-1, 3], 0.05)
        self.assertAlmostEqual(external[-1, 4], 0.05)
        self.assertAlmostEqual(internal[-1, 2], 0.01)

    def test_dc_equivalence_does_not_validate_mismatched_filter_or_epoch(self):
        ticks, pos = dob.toy("external", 20)
        values = dob.translate(ticks, pos, 20)
        np.testing.assert_allclose(values, dob.exact_ratios(20), atol=1e-6, rtol=0)
        self.assertAlmostEqual(abs(values[3]), 1.71284694, places=6)
        self.assertEqual(values[2], 1)
        self.assertGreater(abs(values[4] - 1), 0.05)
        self.assertGreater(abs(values[3] - 1), 0.7)

    def test_shaft_is_not_contact_for_native_motor_only_case(self):
        dat, check = dob.p6_port("motor", dob.DT)
        self.assertTrue(np.all(dat[:, 1] == 0))
        self.assertGreater(check["max_shaft_as_contact_error_nm"], 0.1)
        self.assertLess(check["max_reconstructed_error_nm"], 1e-3)
        self.assertGreater(check["max_10pct_j_error_nm"], 1e-3)

    def test_centered_link_balance_converges_at_known_inertia(self):
        _, coarse = dob.p6_port("link", dob.DT)
        _, fine = dob.p6_port("link", dob.DT / 2)
        self.assertGreater(coarse["max_shaft_as_contact_error_nm"], 1.0)
        ratio = coarse["max_reconstructed_error_nm"] / fine["max_reconstructed_error_nm"]
        self.assertGreater(ratio, 3.8)
        self.assertLess(fine["max_reconstructed_error_nm"], 1e-3)

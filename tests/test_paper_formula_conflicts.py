"""Synthetic numerical regression gates, not original-paper reproduction acceptance."""

from unittest import TestCase

import numpy as np

from benchmarks import choi_sign_witness, zwerger_stationary_witness


class ChoiSignTests(TestCase):
    def test_closed_loop_sign_and_observer_identity(self):
        for rpm in (500, 1000, 2000):
            with self.subTest(rpm=rpm):
                negative_trace, negative = choi_sign_witness.simulate(rpm, -1)
                positive_trace, positive = choi_sign_witness.simulate(rpm, 1)
                self.assertTrue(negative["rated_current_exceeded_stop"])
                self.assertGreater(negative["terminal_current_A"], 30)
                self.assertFalse(negative["complete"])
                self.assertTrue(positive["complete"])
                self.assertEqual(positive["limited_ticks"], 0)
                self.assertLess(positive["q_steady_rms_A"], 0.02)
                for trace, result, sign in (
                    (negative_trace, negative, -1), (positive_trace, positive, 1)
                ):
                    fine, fine_result = choi_sign_witness.simulate(rpm, sign, 16)
                    self.assertEqual(result["ticks"], fine_result["ticks"])
                    np.testing.assert_allclose(trace[:, 2:4], fine[:, 2:4],
                                               atol=1e-6, rtol=0)
                    self.assertLess(result["max_DOB_identity_residual_V_s"], 1e-6)


class ZwergerStationaryTests(TestCase):
    def test_stationary_inductance_must_not_drift(self):
        body_trace, body = zwerger_stationary_witness.simulate(False)
        listing_trace, listing = zwerger_stationary_witness.simulate(True)
        self.assertEqual(body["steps"], 1000)
        self.assertEqual(listing["steps"], 1000)
        self.assertTrue(np.isfinite(body_trace).all())
        self.assertTrue(np.isfinite(listing_trace).all())
        self.assertLess(body["max_abs_L_error_H"], 1e-15)
        self.assertGreater(listing["max_abs_L_error_H"], 1e-7)
        self.assertLess(abs(listing["last_current_A"] - 2.0), 1e-3)

    def test_jacobian_for_both_transition_rules(self):
        x = np.array([1.9, 0.0051])
        for listing in (False, True):
            _, analytic = zwerger_stationary_witness.transition(x, listing)
            fd = np.empty((2, 2))
            for j, step in enumerate((1e-5, 1e-8)):
                eps = np.zeros(2)
                eps[j] = step
                plus = zwerger_stationary_witness.transition(x + eps, listing)[0]
                minus = zwerger_stationary_witness.transition(x - eps, listing)[0]
                fd[:, j] = (plus - minus) / (2 * step)
            np.testing.assert_allclose(analytic, fd, atol=1e-6, rtol=1e-6)

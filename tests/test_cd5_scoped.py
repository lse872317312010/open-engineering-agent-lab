"""Small regression gates for the manually executed deep paper witnesses."""

import math
import unittest

import numpy as np

from benchmarks import cd5_he_zero_gate as he


class TestHeGating(unittest.TestCase):
    def test_full_and_half_clock_acceptance(self):
        for rpm, full, half in ((500, .875, .925), (2000, .5, .7), (3000, .25, .55)):
            self.assertAlmostEqual(he.geometry(rpm, he.T)["both_exact"], full)
            self.assertAlmostEqual(he.geometry(rpm, he.T/2)["both_exact"], half)

    def test_reverse_and_standstill_are_not_polarity_proof(self):
        w = 2000 * math.tau / 60 * he.P.pole_pairs
        # A phase is exactly at zero, which the signed reverse threshold cannot reject.
        self.assertTrue(he.gate(1j, 0., -w, he.T/2, absolute=False))
        self.assertFalse(he.gate(1j, 0., -w, he.T/2, absolute=True))
        self.assertTrue(he.gate(1j, 0., 0., he.T/2))
        self.assertFalse(he.gate(0j, 0., 0., he.T/2, strict=True))


class TestChoiRecovery(unittest.TestCase):
    def test_case_inventory_and_cap_is_conditional(self):
        try:
            from benchmarks import cd5_choi_recovery as choi
        except ModuleNotFoundError as exc:
            if exc.name == "scipy":
                self.skipTest("optional scipy reference")
            raise
        self.assertEqual(len(choi.cases()), 39)
        self.assertEqual(len(set(choi.cases())), 39)
        err = np.array([20., 20.])
        self.assertGreater(choi.W_update(5000., err, True, "source_candidate"), 5000.)
        self.assertEqual(choi.W_update(5000., err, True, "cap"), 5000.)
        self.assertLess(choi.W_update(5000., err, True, "clip_gated"), 5000.)

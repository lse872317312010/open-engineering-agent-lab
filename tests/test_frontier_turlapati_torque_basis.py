"""Source rank-invariant and native prediction witnesses."""

import unittest

import numpy as np

from benchmarks import frontier_turlapati_torque_basis as t


class TurlapatiBasisTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.r=t.run()

    def test_rank_and_piecewise(self):
        self.assertEqual(len(self.r["cases"]),18)
        for q in self.r["cases"]:
            want=5 if q["state_family"]=="constant_positive" else (
                8 if q["mode"]=="literal_sum" else 9)
            self.assertEqual(q["rank"],want)
            if q["mode"]=="literal_sum":
                self.assertLessEqual(q["gauge_max"],1e-13)

    def test_native_and_load_negative(self):
        r=self.r
        self.assertEqual(r["native_holdout_evaluations"],6002)
        for k in ("max_native_vs_reference_Nm","max_gauge_prediction_difference_Nm",
                  "max_external_residual_Nm","synthetic_load_contamination_residual_max_Nm"):
            self.assertLess(r[k],1e-12)
        self.assertAlmostEqual(r["fitted_offset_Nm"]-r["shifted_offset_Nm"],.7)
        self.assertAlmostEqual(r["zero_velocity_literal_coulomb_Nm"],-.1)
        self.assertEqual(r["zero_velocity_piecewise_coulomb_Nm"],0.)

    def test_source_scope_and_invalid(self):
        self.assertFalse(self.r["hardware_acceptance"])
        self.assertFalse(self.r["full_paper_acceptance"])
        self.assertEqual(self.r["source_measured_raw_rows"],0)
        self.assertTrue(self.r["author_basis_count_alpha_and_gate_unverified"])
        for x,a,mode in (
            (np.zeros((2,2)),1.5,"literal_sum"),
            (np.zeros((2,3)),0.,"literal_sum"),
            (np.full((2,3),np.nan),1.5,"literal_sum"),
            (np.zeros((2,3)),1.5,"not reviewed"),
        ):
            with self.assertRaises(ValueError):
                t.design(x,a,mode)

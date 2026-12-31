"""Independent unit-coordinate covariance checks."""

import math
import unittest

from benchmarks import classic_albu_coordinate_margin as m


class CoordinateMarginTest(unittest.TestCase):
    def test_invariance(self):
        r = m.run()
        self.assertIsNone(r["source_pdf_sha256"])
        self.assertFalse(r["original_numerical_acceptance"])
        self.assertFalse(r["hardware_acceptance"])
        for g, case in zip(m.GAINS, r["cases"], strict=True):
            kp, kd, kt, ks = g
            dth = kd/(1+kt)
            c = m.D - (ks*m.K+m.D)/(1+kt)
            # Independent scalar polar eigenvalue criterion for 2x2 matrix.
            eig = (dth+m.D-math.hypot(dth-m.D, c))/2
            self.assertGreater(eig,0)
            nominal = case["rows"][2]
            for x in case["rows"]:
                ell = x["lever_m_per_rad"]
                self.assertAlmostEqual(x["schur"]*ell**2, nominal["schur"])
                self.assertAlmostEqual(x["determinant"]*ell**4, nominal["determinant"])
                self.assertAlmostEqual(x["fixed_rotary_velocity_dissipation_W"],nominal["schur"])
                self.assertTrue(x["physical_positive"])
        self.assertFalse(r["cases"][0]["rows"][2]["literal_positive"])
        self.assertTrue(r["cases"][0]["rows"][4]["literal_positive"])

    def test_bad_coordinate(self):
        for x in (0.,-1.,float("nan"),float("inf")):
            with self.assertRaises(ValueError):
                m.margins(*m.GAINS[0],x)

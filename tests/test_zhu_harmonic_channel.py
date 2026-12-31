"""Source-clock covariance, exact conditional response and native port bounds."""

import math
import unittest

from benchmarks import zhu_harmonic_channel as m


class ZhuHarmonicChannelTest(unittest.TestCase):
    def test_source_and_response(self):
        r=m.run()
        self.assertEqual(r["source_table3_pp_A"],[1.1,.5,.2])
        self.assertEqual(r["source_table4_sixth_amplitude_A"],[.21,.168,.075])
        self.assertIsNone(r["source_pdf_sha256"])
        self.assertFalse(r["original_numerical_acceptance"])
        self.assertEqual(len(r["channels"]),12)
        self.assertTrue(all(x["gain_real_A_per_V"]>0 for x in r["channels"]))
        for reproject in (False, True):
            for seq in (-1,1):
                v=[x["gain_abs_A_per_V"] for x in r["channels"]
                   if x["seq"]==seq and x["reproject"]==reproject]
                self.assertLess(v[0],v[1])
                self.assertLess(v[1],v[2])
        self.assertLess(max(x["scalar_parity_A_per_V"] for x in r["channels"]),1e-12)
        self.assertLess(max(x["periodic_state_residual"] for x in r["channels"]),1e-10)
        self.assertEqual(sum(x["holds"] for x in r["native_single_hold_port_probes"]),9)
        self.assertLess(max(x["issued_prior_port_error_A"]
                            for x in r["native_single_hold_port_probes"]),1e-8)
        self.assertAlmostEqual(r["ideal_deadtime"]["d_amplitude_V"],
                               6*r["ideal_deadtime"]["q_amplitude_V"])

    def test_covariance_analytic(self):
        for rpm in (50,100,250):
            c=m.covariance(rpm,4000)
            for v,e in zip(c["literal_X_eigenvalues"],(.5,.5,1),strict=True):
                self.assertAlmostEqual(v,e,places=13)
            # Rayleigh quotient of the DC unit vector for arbitrary window is 1.
            for n in (3,7,3999):
                c=m.covariance(rpm,n)
                self.assertGreaterEqual(c["literal_X_eigenvalues"][-1]+1e-14,1)
                self.assertGreater(c["literal_X_eigenvalues"][-1],(1+math.sqrt(2))/4)
            self.assertAlmostEqual(m.covariance(rpm,4000)["literal_Y_eigenvalues"][-1],.5)
        with self.assertRaises(ValueError):
            m.response(0,False,1)
        with self.assertRaises(ValueError):
            m.response(50,False,0)
        with self.assertRaises(ValueError):
            m.covariance(50,0)

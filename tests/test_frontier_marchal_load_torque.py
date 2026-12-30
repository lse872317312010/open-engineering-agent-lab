"""Marchal source convention, measurement-scope and optional exact log tests."""

import os
import unittest
from pathlib import Path

import numpy as np

from benchmarks import frontier_marchal_load_torque as m


class MarchalTests(unittest.TestCase):
    def test_native_and_coordinate_negative(self):
        model,_=m.model()
        for j in (2,3):
            v=np.array([-.03,0.,.03,.5])
            a=np.array([.2,-.1,.03,-.4])
            t=np.array([4.,5.,2.,7.])
            g=np.tanh(20*v)
            n=np.array([m.native(model,j,float(x),float(y),float(z),float(s))
                        for x,y,z,s in zip(t,v,a,g,strict=True)])
            np.testing.assert_allclose(n,m.reference(j,t,v,a),rtol=0.,atol=1e-12)
            if j==3:
                self.assertGreater(m.rms(n-m.reference(j,t,v,a,wrong_frame=True)),1.)
        with self.assertRaises(ValueError):
            m.native(model,1,0.,0.,0.,0.)
        with self.assertRaises(ValueError):
            m.native(model,2,0.,0.,0.,1.1)

    def test_invalid_source_shape(self):
        with self.assertRaises(ValueError):
            m.load(b"0 0\n1 1\n")
        with self.assertRaises(ValueError):
            m.verified_assets(Path("missing-marchal-source"))

    @unittest.skipUnless(os.getenv("OEAL_MARCHAL_SOURCE"),"author source bytes absent")
    def test_actual_author_measurements(self):
        r=m.run(m.verified_assets(Path(os.environ["OEAL_MARCHAL_SOURCE"])))
        self.assertEqual(r["source_logged_joint_rows"],152212)
        self.assertEqual(r["native_evaluations"],304424)
        self.assertEqual(r["source_measured_load_torque_rows"],0)
        self.assertLess(r["original_author_code_diff_Nm"],1e-10)
        self.assertLess(r["literal_sgn_reference_diff_Nm"],1e-10)
        self.assertEqual(len(r["per_file"]),16)
        self.assertGreater(min(v["literal_sgn_difference_rms_Nm"] for v in r["per_file"]),1.)
        self.assertGreater(max(v["degrees_as_radians_difference_rms_Nm"] for v in r["per_file"]),
                           9000.)
        self.assertTrue(all(v["no_elbow_frame_reversal_difference_rms_Nm"]>4.
                            for v in r["per_file"] if v["joint"]==3))
        self.assertFalse(r["hardware_acceptance"])
        self.assertFalse(r["source_MuJoCo_calibration_rerun"])

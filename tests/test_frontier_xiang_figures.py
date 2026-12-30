"""Unit regressions for the Xiang figure evidence adapter, not experimental data."""

import unittest

import numpy as np

from benchmarks import frontier_xiang_figures as xiang


class XiangFigureAudit(unittest.TestCase):
    def test_component_connectivity(self):
        mask=np.zeros((10,10),dtype=bool)
        mask[1,1:3]=True
        mask[2,2]=True
        mask[8,8]=True
        out=xiang._components(mask)
        self.assertEqual(out[0],(1,8.,8.))
        self.assertEqual(out[1][0],3)
        self.assertAlmostEqual(out[1][1],5/3)
        self.assertAlmostEqual(out[1][2],4/3)

    def test_compiled_eq22_and_mirrored_sign(self):
        model=xiang._compile()
        for sign in (-1,1):
            points=[(150,541+sign*i*145,311.5-sign*(.75*i+1.4)*(575/6))
                    for i in (.6,1.1,2.)]
            result=xiang._side(points,sign,model)
            self.assertAlmostEqual(result["R_ohm"],.75,places=12)
            self.assertAlmostEqual(result["U_dead_magnitude_V"],1.4,places=12)
            self.assertLess(result["R_pixel_bound_ohm"][0],.75)
            self.assertGreater(result["R_pixel_bound_ohm"][1],.75)
            self.assertGreater(sign*result["points"][-1]["eq21_voltage_error_V"],0)
            self.assertLess(sign*result["points"][-1]["nominal_2ohm_voltage_error_V"],0)

    def test_missing_or_overlapping_outer_markers_are_rejected(self):
        model=xiang._compile()
        for points in ([],[(150,630,130)]*3):
            with self.assertRaises(ValueError):
                xiang._side(points,1,model)

    def test_residual_does_not_hide_outlier_outside_near_zero(self):
        image=np.full((365,1000,3),255,dtype=np.uint8)
        image[146,598:989]=[255,0,0]
        image[20,900]=[255,0,0]
        result=xiang._residual(image)
        self.assertGreater(result["max_visible_abs_residual_V"],.2)
        self.assertFalse(result["visible_consistent_with_source_claim"])

    def test_incomplete_visible_curve_rejected(self):
        image=np.full((365,1000,3),255,dtype=np.uint8)
        with self.assertRaises(ValueError):
            xiang._residual(image)


if __name__=="__main__":
    unittest.main()

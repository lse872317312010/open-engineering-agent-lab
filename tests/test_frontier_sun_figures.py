"""Sun source geometry adapter unit regressions, no source waveform duplication."""
import math
import unittest
from pathlib import Path

import numpy as np

from benchmarks import frontier_sun_figures as sun


class SunFigureAudit(unittest.TestCase):
    def test_translation_and_noncollinear_extra_vertex(self):
        a=np.array([[0.,0.],[1.,1.],[2.,0.]])
        self.assertEqual(sun._path_compare(a,a),(0.,0))
        self.assertEqual(sun._path_compare(a,np.array([[0.,0.],[.5,.5],[1.,1.],[2.,0.]])),
                         (0.,1))
        err,n=sun._path_compare(a,np.array([[0.,0.],[.5,.8],[1.,1.],[2.,0.]]))
        self.assertEqual(n,1)
        self.assertGreater(err,.1)
        with self.assertRaises(ValueError):
            sun._path_compare(a,np.repeat(a,2,axis=0))

    def test_window_time_weighted_linear_geometry(self):
        v=np.array([[0.,0.],[1.,-2.]])
        s=sun._window_stats(v,0,1,0,1,0,.6)
        self.assertAlmostEqual(s["geometric_mean_A"],1)
        self.assertAlmostEqual(s["geometric_std_A"],math.sqrt(1/3))
        self.assertEqual(s["peak_to_peak_A"],2)

    def test_vertical_segments_preserve_extrema_not_time_weight(self):
        v=np.array([[0.,0.],[.5,0.],[.5,-3.],[.5,0.],[1.,0.]])
        s=sun._window_stats(v,0,1,0,1,0,.6)
        self.assertEqual(s["peak_to_peak_A"],3)
        self.assertEqual(s["geometric_mean_A"],0)
        self.assertEqual(s["vertical_segments"],2)

    def test_reject_incomplete_window(self):
        v=np.array([[0.,0.],[.5,-2.]])
        with self.assertRaises(ValueError):
            sun._window_stats(v,0,1,0,1,0,.6)

    def test_invalid_source_size_rejected(self):
        # Read-only, existing local non-source file.
        with self.assertRaises(ValueError):
            sun._verified_pdf(Path(__file__))


if __name__=="__main__":
    unittest.main()

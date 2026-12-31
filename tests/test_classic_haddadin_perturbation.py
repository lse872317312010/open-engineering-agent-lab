import importlib.util
import os
import unittest
from pathlib import Path
from types import SimpleNamespace

from benchmarks.classic_haddadin_perturbation import (
    ARCHIVE,
    absv,
    affine_interval,
    compare,
    exact,
    peak_interval,
    run,
)


class Perturbation(unittest.TestCase):
    def test_geometry(self):
        # Exact known linear path with signed crossing, full inner and outer bounds.
        def p(x,y):
            return SimpleNamespace(x=x,y=y)
        items=[("l",p(0,20),p(50,0)),("l",p(50,0),p(100,-20))]
        lo,hi=peak_interval(items,1.,4.,0.,100.,20.,-20.,-2.,2.)
        self.assertLess(lo,1.2)
        self.assertGreater(hi,1.2)
        self.assertGreater(hi,lo)
        self.assertEqual(absv((-1.,2.)),(0.,2.))
        self.assertEqual(compare((0.,1.),(1.1,2.)),"velocity_lower")
        self.assertEqual(compare((1.,2.),(0.,.9)),"momentum_lower")
        self.assertEqual(compare((0.,1.),(.9,2.)),"overlap_unresolved")
        with self.assertRaises(ValueError):
            affine_interval(.5,0.,.5,0.,1.)
        with self.assertRaises(ValueError):
            peak_interval(items,2.,2.,0.,100.,20.,-20.,-2.,2.)
        with self.assertRaises(ValueError):
            exact("/missing",ARCHIVE)

    @unittest.skipUnless(os.getenv("OEAL_HADDADIN_PERTURBATION_ARCHIVE"),
                         "exact local source archive")
    def test_source_identity(self):
        self.assertEqual(len(exact(Path(os.environ["OEAL_HADDADIN_PERTURBATION_ARCHIVE"]),
                                   ARCHIVE)),ARCHIVE[0])

    @unittest.skipUnless(os.getenv("OEAL_HADDADIN_PERTURBATION_ARCHIVE") and
                         importlib.util.find_spec("fitz"),"optional exact decoder/source")
    def test_actual(self):
        r=run(Path(os.environ["OEAL_HADDADIN_PERTURBATION_ARCHIVE"]))
        for window in ("perturbed","full_perturbed_display"):
            self.assertEqual([x["windows"][window]["ordering"] for x in r["fig7"]],
                             ["velocity_lower"]*4+["momentum_lower"]*3)
        self.assertEqual([x["windows"]["pre"]["ordering"] for x in r["fig7"]],
                         ["overlap_unresolved"]*7)
        self.assertEqual([x["windows"]["post"]["ordering"] for x in r["fig7"]],
                         ["overlap_unresolved","momentum_lower"]+
                         ["overlap_unresolved"]*5)
        self.assertEqual([x["path_split_count"] for x in r["fig7"]],[0,1,0,1,0,0,0])
        self.assertTrue(r["fig8_metric_unspecified"])
        self.assertTrue(r["fig8_friction_0.5_not_marker"])
        e=r["fig8_display_ordinate_Nm"]
        self.assertLess(e["torque_filter_300Hz"][1],e["velocity_filter_300Hz"][0])
        self.assertLess(e["friction_0.4Nm"][1],e["friction_0.6Nm"][0])

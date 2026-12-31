import importlib.util
import os
import unittest
from pathlib import Path
from types import SimpleNamespace

import numpy as np

from benchmarks.classic_wensing_imf_fig10 import (
    algebra,
    curve_window,
    matrix_metrics,
    run,
    source_pdf,
)


class MatrixNecessity(unittest.TestCase):
    def test_witnesses(self):
        a,b=algebra()
        self.assertGreater(a["directional_product"],a["imf"])
        self.assertLess(b["directional_product"],b["imf"])
        for w in (a,b):
            self.assertLessEqual(w["imf"],min(w["directional"]))
            self.assertAlmostEqual(w["imf"],w["generalized_eigen_product"],14)
            self.assertLess(w["congruence_directional_error"],1e-14)
        with self.assertRaises(ValueError):
            matrix_metrics(np.eye(3),np.eye(3)*1.01,np.eye(3))
        with self.assertRaises(ValueError):
            matrix_metrics(np.eye(3),np.eye(3)*-.01,np.eye(3))

    def test_no_hidden_or_missing_source(self):
        points=[SimpleNamespace(x=i,y=50) for i in range(158)]
        d={"items":[("l",a,b) for a,b in zip(points[:-1],points[1:],strict=True)],
           "width":.90198}
        self.assertIsNone(curve_window(d,1,(0,30,100,100),(29,49,31,51)))
        self.assertIsNotNone(curve_window(d,1,(0,30,100,100),(29,10,31,20)))
        with self.assertRaises(ValueError):
            source_pdf(Path("/missing"))

    @unittest.skipUnless(os.getenv("OEAL_WENSING_IMF_ARCHIVE"),"exact private source archive")
    def test_exact_source_identity(self):
        self.assertEqual(len(source_pdf(Path(os.environ["OEAL_WENSING_IMF_ARCHIVE"]))),4871537)

    @unittest.skipUnless(
        os.getenv("OEAL_WENSING_IMF_ARCHIVE") and importlib.util.find_spec("fitz"),
        "exact source and optional PDF parser",
    )
    def test_exact_source(self):
        r=run(Path(os.environ["OEAL_WENSING_IMF_ARCHIVE"]))
        self.assertEqual(len(r["rows"]),35)
        self.assertEqual(r["relation_counts"],{"resolved_order":102,"overlap_unresolved":3})
        self.assertEqual(r["visible_diagonal_hypothesis_rows"],35)
        self.assertEqual(r["diagonal_equality_compatible_rows"],26)
        self.assertEqual(r["raw_graphical_box_outside_unit_count"],4)


if __name__=="__main__":
    unittest.main()

import math
import os
import unittest
from pathlib import Path

from benchmarks import wang_fig10_signed_sensitivity as m


class WangFig10(unittest.TestCase):
    def test_nominal_signed_port(self):
        v1, e1, w1 = m.transfer(-0.02, 1, "voltage")
        v2, e2, _ = m.transfer(-0.02, 2, "voltage")
        self.assertAlmostEqual(abs(v1), 3.8870336512143937)
        self.assertAlmostEqual(abs(v2), 0.15581828907495202)
        self.assertGreater(w1, 3.8)
        self.assertLess(max(e1, e2), 1e-9)
        self.assertGreater(abs(v1), 40 * abs(m.transfer(0.02, 1, "voltage")[0]))
        self.assertAlmostEqual(abs(m.transfer(0.0, 2, "noise")[0]), 1.0)
        for args in (
            (math.nan, 1, "noise"),
            (0.51, 1, "voltage"),
            (0.0, 3, "noise"),
            (0.0, 1, "invalid"),
        ):
            with self.assertRaises(ValueError):
                m.transfer(*args)

    def test_bezier_guards(self):
        self.assertEqual(m.ys([(0.0, 0.0), (2.0, 4.0)], 0.5, 1.5), [1.0, 3.0])
        self.assertEqual(m.ys([(0.0, 0.0), (2.0, 4.0)], 3.0, 4.0), [])
        self.assertLessEqual(
            max(m.ys([(0.0, 0.0), (0.0, 1.0), (2.0, 1.0), (2.0, 0.0)], 0.99, 1.01)), 1.0
        )
        with self.assertRaises(ValueError):
            m.exact(Path(__file__), m.PDF_SHA)

    def test_actual_source_optional(self):
        p = os.environ.get("OEAL_WANG_FIG10_PDF")
        if not p:
            self.skipTest("exact operator-local publisher PDF not supplied")
        from importlib.util import find_spec

        if find_spec("fitz") is None:
            self.skipTest("optional PyMuPDF unavailable for source vector extraction")
        r = m.experiment(Path(p))
        rows = r["rows"]
        self.assertEqual(len(rows), 54)
        self.assertEqual(sum(x["wide_status"] == "within" for x in rows), 52)
        self.assertEqual(sum(x["primary_status"] == "within" for x in rows), 49)
        self.assertEqual(sum(x["wide_status"] == "axis_ceiling_not_numeric" for x in rows), 2)
        self.assertLess(max(x["factorized_parity"] for x in rows), 1e-9)
        self.assertFalse(r["original_numerical_acceptance"])


if __name__ == "__main__":
    unittest.main()

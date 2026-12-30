"""Conditional source-vector metric and exact old-result tests."""

import importlib.util
import os
import unittest
from pathlib import Path

import numpy as np

from benchmarks import wrobel_fig7_source_metrics as m


class WrobelVector(unittest.TestCase):
    def test_piecewise_and_right_censor(self):
        x = np.array([[0.0, 0.0], [1.0, 2.0], [2.0, 0.0], [3.0, 1.0]])
        self.assertAlmostEqual(m.last_outside([x], 0.0, 3.0, 0.5), 2.5)
        self.assertIsNone(m.last_outside([x], 0.0, 3.0, 1.5))
        self.assertAlmostEqual(m.last_outside([x], 0.0, 3.0, 0.5, 1.5), 2.5)
        self.assertIsNone(m.last_outside([x], 0.0, 4.0, 0.5))
        with self.assertRaises(ValueError):
            m.last_outside([x], 0.0, 3.0, 1.5, 0.5)
        self.assertIsNone(m.guarded_metric([x], 0.0, 3.0, 1.0, 0.1, 0.2, 0.01)["interval_s"][1])

    def test_bad_source(self):
        with self.assertRaises(ValueError):
            m.exact("/missing-wrobel-source", m.PDF_SHA, 4145391)

    @unittest.skipUnless(
        os.getenv("OEAL_WROBEL_FIG7_SOURCE_PDF")
        and os.getenv("OEAL_WROBEL_FIG7_PRIOR")
        and importlib.util.find_spec("fitz"),
        "exact source and optional PyMuPDF",
    )
    def test_actual(self):
        r = m.run(
            Path(os.environ["OEAL_WROBEL_FIG7_SOURCE_PDF"]),
            Path(os.environ["OEAL_WROBEL_FIG7_PRIOR"]),
        )
        self.assertEqual(len(r["velocity"]), 10)
        self.assertEqual(len(r["torque"]), 10)
        self.assertLess(max(v["center_gap_pu"] for v in r["same_source_zoom_checks"]), 0.002)
        for q in r["source_pair_deltas"]:
            a = q["single_minus_multi"]["rise90"]
            self.assertTrue(0 < a["center_s"] < 0.05)
            self.assertLess(a["interval_s"][0], 0)
            self.assertGreater(a["interval_s"][1], 0)
        rows = [q for row in r["prior_native_rise"] for q in row["comparisons"]]
        self.assertEqual(sum(q["in_display"] is False for q in rows), 6)
        self.assertEqual(sum(q["in_display"] is None for q in rows), 10)
        self.assertFalse(any(q["in_display"] is True for q in rows))
        self.assertFalse(r["native_rerun"])

"""Small rectangle reference and optional exact source replay."""

import importlib.util
import os
import unittest
from pathlib import Path

import numpy as np

from benchmarks import mai_mixed_holonomy as m


class TestMixedHolonomy(unittest.TestCase):
    def test_exact_polynomial_conservative(self):
        r, t = np.meshgrid(np.arange(5.0) * 0.01, np.arange(5.0) * 0.02, indexing="ij")
        # W'=.4*r**2*t**2 + r*t + cos(theta) gauge.
        a = 0.8 * r * t * t + t
        b = 0.8 * r * r * t + r
        for w in m.QUADS.values():
            self.assertLess(abs(m.rectangle(a, b, 0.01, 0.02, w)), 1e-15)
            self.assertLess(abs(m.rectangle(a, b + np.cos(t), 0.01, 0.02, w)), 1e-15)
            self.assertGreater(abs(m.rectangle(a, -b, 0.01, 0.02, w)), 1e-4)

    def test_split(self):
        self.assertEqual(m.check_split(), [6750, 6750])

    def test_guards(self):
        a = np.zeros((5, 5))
        b = a.copy()
        b[1, 1] = float("nan")
        with self.assertRaises(ValueError):
            m.rectangle(a, b, 1.0, 1.0, m.QUADS["fine_simpson"])
        with self.assertRaises(ValueError):
            m.rectangle(a[:4], a, 1.0, 1.0, m.QUADS["fine_simpson"])

    @unittest.skipUnless(
        importlib.util.find_spec("scipy") and os.getenv("OEAL_MAI_SOURCE_ROOT"),
        "exact source/optional SciPy",
    )
    def test_source(self):
        r = m.source_replay(Path(os.environ["OEAL_MAI_SOURCE_ROOT"]))
        self.assertFalse(r["native_model_admitted"])
        self.assertFalse(r["fit_performed"])
        self.assertLess(r["independent_scalar_simpson_max_error_normalized_J"], 1e-12)
        self.assertEqual([g["rectangles"] for g in r["groups"]], [270, 270])
        for g in r["groups"]:
            self.assertLess(g["gauge_cancellation_error_normalized_J"], 1e-12)
            self.assertGreater(g["zero_excluded_empirical_quadrature_range_count"], 0)

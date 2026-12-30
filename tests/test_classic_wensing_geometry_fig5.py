import importlib.util
import math
import os
import tempfile
import unittest
from pathlib import Path

from benchmarks import classic_wensing_geometry_fig5 as m

PDF = os.environ.get("OEAL_WENSING_PDF")
HAS_FITZ = importlib.util.find_spec("fitz") is not None


class WensingGeometryTest(unittest.TestCase):
    def test_fit_and_uncertainty_counterexamples(self):
        data = [(1.0, 2.0), (2.0, 4.0), (3.0, 6.0)]
        f = m.fit(data, (0.01, 0.01))
        self.assertAlmostEqual(f["exponent"], 2.0)
        lo, hi = m.predicted_bounds(f, 4.0, (0.01, 0.01))
        self.assertLess(lo, 8.0)
        self.assertGreater(hi, 8.0)
        self.assertLess(hi, 9.0)
        for bad in ([(1.0, 1.0), (1.0, 2.0)], [(1.0, 1.0), (2.0, math.nan)]):
            with self.assertRaises(ValueError):
                m.fit(bad)
        with self.assertRaises(ValueError):
            m.fit(data, (1.0, 0.01))
        with self.assertRaises(ValueError):
            m.aggregate(data, 2.0, 2.0, [(0.01, 0.01), (0.02, 0.02)])

    def test_ideal_geometry_and_wrong_domain(self):
        i = m.ideal_check()
        c = m.compiler_check()
        self.assertEqual(c["compared_outputs"], 100)
        self.assertLess(c["max_absolute_error"], 1e-12)
        self.assertEqual(i["fixed_mass_fixed_output_cases"], 5)
        self.assertLess(i["max_algebraic_error"], 1e-12)
        self.assertEqual(i["unconstrained_double_radius_fixed_length_reflected_inertia_ratio"], 0.5)
        for geometry in ((0, 1), (-1, 1), (1, math.nan)):
            with self.assertRaises(ValueError):
                m.ideal_ratios(*geometry)

    @unittest.skipUnless(PDF and HAS_FITZ, "private exact PDF and optional vector parser required")
    def test_exact_source_aggregates_and_holdout(self):
        r = m.build(PDF)
        expected = (
            (15, -1.5843647331017834, 6),
            (17, 0.8189698041640033, 6),
            (48, 4.128817093360942, 5),
        )
        for (name, _printed, _color), (unique, k, held) in zip(m.METRICS, expected, strict=True):
            metric = r["metrics"][name]
            self.assertEqual(metric["distinct_marker_centers"], unique)
            self.assertEqual(metric["held_paths"], 6)
            self.assertEqual(metric["train_family_count"], 8)
            self.assertAlmostEqual(metric["fits"]["all_paths"]["exponent"], k, places=12)
            self.assertEqual(metric["holdout"]["center_band"]["individual_path_overlap"], held)
            self.assertEqual(metric["holdout"]["marker_band"]["individual_path_overlap"], 6)
        with tempfile.TemporaryDirectory() as temp:
            p = Path(temp) / "tamper.pdf"
            raw = Path(PDF).read_bytes()
            p.write_bytes(raw[:-1] + bytes([raw[-1] ^ 1]))
            with self.assertRaisesRegex(ValueError, "digest differs"):
                m.build(p)
            alias = Path(temp) / "alias.pdf"
            alias.symlink_to(PDF)
            with self.assertRaisesRegex(ValueError, "unlinked"):
                m.build(alias)


if __name__ == "__main__":
    unittest.main()

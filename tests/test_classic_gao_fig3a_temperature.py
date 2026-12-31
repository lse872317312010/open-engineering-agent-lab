import os
import unittest
from importlib.util import find_spec
from pathlib import Path
from unittest.mock import patch

from benchmarks import classic_gao_fig3a_temperature as m


class GaoFig3ATemperature(unittest.TestCase):
    def test_arithmetic_and_guards(self):
        for T in m.TEMPERATURES:
            self.assertEqual(m.direct(0, T), 0.0)
            self.assertAlmostEqual(m.direct(-50, T), -m.direct(50, T))
            self.assertGreater(m.direct(50, T), m.direct(25, T))
        self.assertEqual(m.interval_score((100, 110), (105, 115))[0], 0.0)
        lo, hi, overlap = m.interval_score((-110, -100), (-90, -80))
        self.assertAlmostEqual(lo, 10 / 90)
        self.assertAlmostEqual(hi, 30 / 80)
        self.assertFalse(overlap)
        with self.assertRaises(ValueError):
            m.interval_score((1, 2), (-1, 1))
        with self.assertRaises(ValueError):
            m.run(Path("missing.pdf"))
        with self.assertRaises(ValueError):
            m.gao_features(50, 298.15, 0)
        self.assertGreater(m.direct(50, 15), m.direct(50, 40))

    @unittest.skipUnless(
        os.getenv("OEAL_GAO_FIG3A_PDF") and find_spec("fitz"),
        "exact source and optional vector decoder required",
    )
    def test_actual(self):
        p = Path(os.environ["OEAL_GAO_FIG3A_PDF"])
        with patch.object(m, "NOTE_SHA", "0" * 64), self.assertRaises(ValueError):
            m.run(p)
        r = m.run(p)
        total = r["total"]
        self.assertEqual(r["marker_count"], 492)
        self.assertEqual(total["signed_positive"], 246)
        self.assertEqual(total["bounded_marker_count"], 480)
        self.assertEqual(total["bounded_overlap_count"], 480)
        self.assertEqual(total["ambiguous_sign_excluded"], 12)
        self.assertAlmostEqual(total["center_rmspe"], 0.02127657204637827)
        self.assertGreater(total["bounded_rmspe_interval"][1], r["source_reported_rmspe_less_than"])
        self.assertGreater(total["temperature_independent_eq8_center_rmspe"], 0.13)
        self.assertGreater(total["speed_radians_numeric_wrong_center_rmspe"], 0.5)
        self.assertEqual(r["by_temperature"][-1]["temperature_c"], 40)
        self.assertGreater(r["by_temperature"][-1]["all"]["center_rmspe"], 0.02512)
        self.assertLess(total["max_compiler_decimal_error_permille"], 1e-10)
        self.assertFalse(r["held_out"])

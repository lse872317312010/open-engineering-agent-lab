import cmath
import importlib.util
import math
import os
import unittest
from pathlib import Path
from unittest.mock import patch

from benchmarks import wang_fig10_dcv_pi as m


class DCVFigure(unittest.TestCase):
    def test_gain_and_signed_ports(self):
        x = cmath.exp(-1j * math.tau * m.TARGET * m.TS)
        for mode, mag in zip(m.MODES, (math.sqrt(.5), 10**(-3/20)), strict=True):
            expected = m.gain(mode)
            # Independent bisection from bandwidth requirement, no source-fitting.
            lo, hi = 0., 1/3
            for _ in range(70):
                g = (lo+hi)/2
                if abs(g*x*x/(1-x+g*x*x)) < mag:
                    lo = g
                else:
                    hi = g
            self.assertAlmostEqual((lo+hi)/2, expected["positive_loop_gain"], places=13)
            self.assertLess(expected["negative_root"], 0)
            k = expected["controller_K_V_per_A"]
            self.assertEqual(m.transfer(0., "voltage", k)[0], 0j)
            self.assertAlmostEqual(m.transfer(0., "noise", k)[0].real, -1.)
            self.assertGreater(abs(m.transfer(-.02, "voltage", k)[0]), 3.)
            self.assertLess(abs(m.transfer(.02, "voltage", k)[0]), .1)
            self.assertAlmostEqual(abs(m.transfer(-.02, "noise", k)[0]),
                                   abs(m.transfer(.02, "noise", k)[0]))
        with self.assertRaises(ValueError):
            m.gain("fit")
        with self.assertRaises(ValueError):
            m.transfer(.51, "noise", 1.)

    def test_source_priority(self):
        with patch.object(m, "gain") as f:
            with self.assertRaises(ValueError):
                m.run(Path("/missing"))
            f.assert_not_called()

    @unittest.skipUnless(
        os.getenv("OEAL_WANG_DCV_PDF") and importlib.util.find_spec("fitz"),
        "exact original PDF and optional PyMuPDF",
    )
    def test_actual(self):
        r = m.run(Path(os.environ["OEAL_WANG_DCV_PDF"]))
        self.assertFalse(r["gains_inferred_from_plot"])
        self.assertFalse(r["source_bandwidth_definition_known"])
        self.assertFalse(r["original_native_replayed"])
        self.assertEqual(len(r["rows"]), 54)
        for mode in m.MODES:
            self.assertEqual(r["counts"][mode]["primary_status"],
                             {"within": 25, "outside": 1, "no_vector_support_above_axis": 1})
            self.assertEqual(r["counts"][mode]["wide_status"],
                             {"within": 26, "axis_ceiling_not_numeric": 1})
        self.assertLess(max(v["independent_full_feedback_error"] for v in r["rows"]), 1e-12)
        self.assertGreater(max(v["wrong_removed_plant_pole_error"] or 0 for v in r["rows"]), 3.)

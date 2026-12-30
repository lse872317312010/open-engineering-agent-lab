import importlib.util
import os
import tempfile
import unittest
from pathlib import Path

from benchmarks import frontier_xiang_dual_encoder as m


class DualEncoderTest(unittest.TestCase):
    def test_native_convergence(self):
        a, b = m.native_clock(), m.native_clock(m.DT / 2)
        self.assertEqual((a["native_steps"], b["native_steps"]), (1000, 2000))
        self.assertAlmostEqual(a["frequency_Hz"], 221.9189955, places=6)
        self.assertLess(a["native_max_error"], 4e-4)
        self.assertLess(b["native_max_error"], a["native_max_error"] / 10)
        self.assertAlmostEqual(a["equal_time_blend"], 0)
        self.assertGreater(a["skew_12p8us_max_observed"], 0)
        self.assertLessEqual(a["skew_12p8us_max_observed"], a["skew_12p8us_exact_envelope"])

    def test_wrong_source(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "wrong.pdf"
            p.write_bytes(b"wrong")
            with self.assertRaises(ValueError):
                m.source_guard(p)

    @unittest.skipUnless(
        os.getenv("OEAL_XIANG_DUAL_PDF") and importlib.util.find_spec("PIL"),
        "exact source and optional raster dependency required",
    )
    def test_actual(self):
        r = m.report(Path(os.environ["OEAL_XIANG_DUAL_PDF"]))
        self.assertEqual([a["reducer_color"] for a in r["source_fig11"]], ["red", "blue"])
        self.assertAlmostEqual(r["reducer_rms_center_reduction_percent"], 48.0067448, places=5)
        self.assertLess(r["reducer_rms_box_reduction_percent"][0], 0)
        self.assertGreater(r["reducer_rms_box_reduction_percent"][1], 0)
        self.assertNotEqual(
            r["reducer_rms_center_reduction_percent"], r["wrong_same_red_color_reduction_percent"]
        )
        self.assertFalse(r["hardware_acceptance"])

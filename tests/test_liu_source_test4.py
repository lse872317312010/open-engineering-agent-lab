"""Liu source Test4 independently observed metric windows and identity."""

import json
import os
import struct
import tempfile
import unittest
from pathlib import Path

from benchmarks import liu_source_test4 as m

PDF = os.getenv("OEAL_LIU_TEST4_PDF")
RESULT = os.getenv("OEAL_LIU_TEST4_RESULT")


class Test4(unittest.TestCase):
    def test_metric_tap_pass_through_and_windows(self):
        pack = struct.Struct("<2d").pack
        tap = m.MetricTap(pack, ["time_s", "position_error_rad"], 1, 4, 7)
        values = (0.0, 0.05, 0.01, 0.0, 0.02, 0.005, 0.0)
        for tick, e in enumerate(values):
            row = (tick / m.HZ, e)
            self.assertEqual(tap(*row), pack(*row))
        a, b = tap.local.summary(), tap.suffix.summary()
        self.assertEqual(a["ticks"], 3)
        self.assertEqual(b["ticks"], 6)
        self.assertEqual(a["settling_s"], 2 / m.HZ)
        self.assertEqual(b["settling_s"], 5 / m.HZ)
        self.assertGreater(a["peak_deg"], 2)
        self.assertEqual(a["peak_deg"], b["peak_deg"])
        self.assertEqual(tap.count, 7)
        with self.assertRaises(ValueError):
            tap(10 / m.HZ, 0.0)

    def test_unsettled_and_incomplete(self):
        w = m.Window(2, 4)
        w.add(2, 0.0)
        with self.assertRaises(ValueError):
            w.summary()
        w.add(3, 0.1)
        self.assertIsNone(w.summary()["settling_s"])

    def test_wrong_source(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "bad.pdf"
            p.write_bytes(b"not original")
            with self.assertRaises(ValueError):
                m.verify_source(p)

    @unittest.skipUnless(PDF, "exact source PDF required")
    def test_actual_source(self):
        m.verify_source(PDF)

    @unittest.skipUnless(RESULT, "exact local result required")
    def test_actual_result(self):
        r = json.loads(Path(RESULT).read_bytes())
        self.assertEqual(r["source_sha256"], m.PDF_SHA)
        self.assertEqual(r["core_sha256"], m.PINS)
        self.assertEqual(r["code_sha256"], m.sha(Path(m.__file__).read_bytes()))
        self.assertFalse(r["full_acceptance"])
        self.assertFalse(r["independent_hardware"])
        self.assertEqual(r["native"]["ticks"], m.END)
        self.assertEqual(r["local_pre_edge"]["ticks"], m.EDGE - m.START)
        self.assertEqual(r["full_suffix"]["ticks"], m.END - m.START)
        self.assertNotIn("trace", r["native"])
        self.assertEqual(r["full_suffix"]["settling_s"], r["native"]["settling_s"])
        self.assertEqual(
            r["source_table7"],
            list(
                {"cta": (3.96, 1.06), "standard": (3.72, 0.69), "modified": (3.38, 0.53)}[
                    r["native"]["controller"]
                ]
            ),
        )
        self.assertLess(max(r["independent_retained_trace"]["residual_maxima"].values()), 1e-5)

"""Exact VOR, display, signed adaptation and native two-hold checks."""

import importlib.util
import json
import os
import tempfile
import unittest
from pathlib import Path

from benchmarks import st_mfcc_adaptation_source as m

PDF = os.getenv("OEAL_ST_MFCC_PDF")
RESULT = os.getenv("OEAL_ST_MFCC_RESULT")
RESULT_SHA = "3996467167741197b8e4d78fa8aec1b988cb3a8a7e1e83930d127c4bae57a228"


class STTests(unittest.TestCase):
    def test_wrong_source(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "wrong.pdf"
            p.write_bytes(b"wrong")
            with self.assertRaises(ValueError):
                m.check(p)

    def test_exact_two_holds_and_sign(self):
        r = m.two_holds()
        self.assertEqual(r["actual_native_holds"], 20)
        rows = r["rows"]
        self.assertAlmostEqual(rows[0]["native_second_a"], 0.3670976121213, places=11)
        self.assertEqual(rows[0]["positive_accumulator_direction"], -1)
        self.assertEqual(rows[1]["positive_accumulator_direction"], 1)
        self.assertFalse(rows[0]["direct_exact_divisor_valid"])
        self.assertTrue(rows[1]["direct_exact_divisor_valid"])
        self.assertAlmostEqual(rows[4]["native_second_a"], 0.1, places=11)
        self.assertEqual(rows[4]["direct_exact_output_per_unit_kalpha"], 0)
        self.assertAlmostEqual(rows[6]["native_second_a"], 0.09911635527275, places=11)
        self.assertEqual(rows[6]["direct_output_per_unit_kalpha"], 0)
        self.assertEqual(rows[6]["direct_exact_output_per_unit_kalpha"], 1)
        self.assertTrue(all(x["independent_endpoint_error_a"] < 1e-10 for x in rows))
        self.assertTrue(
            all(
                x["polarity_normalized_negative_exact_direction"]
                == x["target_exact_hold_direction"]
                for x in rows
            )
        )

    @unittest.skipUnless(PDF, "exact local PDF required")
    def test_exact_source(self):
        _, controls = m.check(PDF)
        self.assertEqual(len(controls), 8)
        self.assertTrue(all(row[0] == 3 for row in controls))

    @unittest.skipUnless(
        PDF and importlib.util.find_spec("fitz"), "exact source and optional PyMuPDF"
    )
    def test_source_figure(self):
        f = m.source_figure(PDF)
        self.assertTrue(
            all(x["visible_groups"] == 145 for x in f["visible_reference_pulse_counts"])
        )
        self.assertGreater(f["conservative_min_distinct_peak_span_ms"], f["printed_extent_ms"])
        self.assertFalse(f["source_constant_direct_sign_compatible"])
        self.assertEqual(len(f["alpha_bands"]), 12)

    @unittest.skipUnless(RESULT, "exact local aggregate required")
    def test_exact_aggregate(self):
        raw = Path(RESULT).read_bytes()
        self.assertEqual(m.sha(raw), RESULT_SHA)
        z = json.loads(raw)
        self.assertEqual(z["source_sha256"], m.PDF_SHA)
        self.assertEqual(z["code_sha256"], m.sha(Path(m.__file__).read_bytes()))
        self.assertEqual(z["core_sha256"], m.PINS)
        self.assertEqual(z["strict_source_intake"]["status"], "rejected")
        self.assertFalse(z["full_acceptance"])
        self.assertFalse(z["independent_hardware"])

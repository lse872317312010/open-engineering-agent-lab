"""Exact Wensing Fig4 source and modal comparison, no physical acceptance."""

import importlib.util
import json
import math
import os
import tempfile
import unittest
from pathlib import Path

from benchmarks import wensing_fig4_modes as run


class WensingFig4Tests(unittest.TestCase):
    def test_static_native_and_independent(self):
        model = run.load("wensing")
        for k in run.SAMPLES:
            values, err = run.arithmetic(k, model)
            self.assertLess(err, 1.0e-8)
            self.assertLess(values["lower_mode"], values["upper_mode"])
            self.assertGreater(values["lower_asymptote"], values["lower_mode"])
            self.assertGreater(values["rigid"], values["lower_mode"])
            self.assertAlmostEqual(values["rigid"], 79.88062491629279, places=9)
            self.assertGreater(abs(values["rigid"] - 79.7), 0.1)
        for k in (0.0, -1.0, math.nan):
            with self.assertRaises(ValueError):
                run.arithmetic(k, model)

    @unittest.skipUnless(
        os.getenv("OEAL_WENSING_PDF") and importlib.util.find_spec("fitz"),
        "private exact PDF and optional PyMuPDF required",
    )
    def test_actual_source(self):
        source = Path(os.environ["OEAL_WENSING_PDF"]).absolute()
        r = run.run(source)
        self.assertEqual(r["native_static_model_evaluations"], 9)
        self.assertEqual(r["source_aggregate_comparisons"], 45)
        self.assertEqual(r["source_page"], 4)
        self.assertFalse(r["source_figure_has_sample_clock"])
        self.assertTrue(r["dashed_legend_equation_disagreement"])
        self.assertEqual(r["dashed_legend_text"], {"red": "omega_tilde_1", "blue": "omega_tilde_2"})
        self.assertEqual(r["dashed_geometry_equation"], {"red": "upper_Eq22", "blue": "lower_Eq21"})
        self.assertFalse(r["original_scientific_acceptance"])
        self.assertFalse(r["hardware_acceptance"])
        self.assertEqual(r["historical_strict_point1_Hz_gate"], "not_passed")
        self.assertLess(r["independent_mode_parity_max_Hz"], 1.0e-8)
        for row in r["summary"].values():
            self.assertEqual(row["within_display_intervals"], [9, 9])
            self.assertEqual(row["wrong_rad_s_within"], [0, 0])
        self.assertLess(r["summary"]["lower_mode"]["max_abs_relative_difference"], 0.012)
        self.assertGreater(r["rigid_printed_abs_difference_Hz"], 0.1)

    @unittest.skipUnless(
        os.getenv("OEAL_WENSING_PDF") and importlib.util.find_spec("fitz"),
        "private exact PDF and optional PyMuPDF required",
    )
    def test_atomic_and_negative_identity(self):
        source = Path(os.environ["OEAL_WENSING_PDF"]).absolute()
        with tempfile.TemporaryDirectory() as td:
            d = Path(td).resolve()
            p = d / "result.json"
            run.publish(source, p)
            before = p.read_bytes()
            old = p.stat().st_mtime_ns
            run.publish(source, p, True)
            self.assertEqual(p.read_bytes(), before)
            self.assertEqual(p.stat().st_mtime_ns, old)
            with self.assertRaises(FileExistsError):
                run.publish(source, p)
            self.assertEqual(json.loads(before)["source_pdf_sha256"], run.PDF_SHA)
            p.write_bytes(before + b" ")
            with self.assertRaises(ValueError):
                run.publish(source, p, True)
            bad = d / "bad.pdf"
            bad.write_bytes(source.read_bytes()[:-1] + b"x")
            with self.assertRaises(ValueError):
                run.run(bad)
            link = d / "linked.pdf"
            link.symlink_to(source)
            with self.assertRaises(ValueError):
                run.run(link)
            with self.assertRaises(ValueError):
                run.publish(source, source.parent / "not-created.json")
            with self.assertRaises(ValueError):
                run.publish(source, d / ".." / d.name / "not-created.json")
            self.assertFalse(any(a.name.startswith(".wensing") for a in d.iterdir()))

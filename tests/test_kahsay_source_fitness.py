"""Kahsay source ranking and repeatability-display boundaries."""

import importlib.util
import os
import tempfile
import unittest
from pathlib import Path

from benchmarks import kahsay_source_fitness as p


class KahsayFitnessTests(unittest.TestCase):
    def test_source_rank_and_rounding(self):
        r = p.rank()
        self.assertEqual(len(r["source_rows"]), 30)
        self.assertEqual(r["nominal_double_triple_front"], [[1], [5, 7], [5, 7, 8]])
        self.assertEqual(r["nominal_double_triple_rounding_front"], [[1, 3], [5, 7], [5, 7, 8]])
        self.assertEqual(r["worst_case_front"], [5, 7, 8])
        self.assertEqual(r["worst_case_rounding_front"], [5, 7, 8])
        self.assertEqual(r["all_12_coordinate_front"], [1, 2, 3, 4, 5, 7, 8, 9])
        self.assertEqual(r["all_12_coordinate_rounding_front"], [1, 2, 3, 4, 5, 7, 8, 9])
        self.assertEqual(r["source_final_selected"], 7)
        self.assertEqual(r["source_worst_errors_1e4"][4], [45, 60, 812, 856])
        self.assertEqual(r["source_worst_errors_1e4"][6], [60, 68, 709, 769])
        self.assertEqual(r["source_worst_errors_1e4"][7], [73, 75, 617, 660])

    def test_publish_refusal(self):
        with tempfile.TemporaryDirectory() as d:
            q = Path(d).resolve() / "result.json"
            p.publish(q, b"exact", False)
            p.publish(q, b"exact", True)
            with self.assertRaises(ValueError):
                p.publish(q, b"new", False)
            with self.assertRaises(ValueError):
                p.publish(q, b"new", True)
            self.assertEqual(q.read_bytes(), b"exact")
            a = q.with_name("linked.json")
            a.symlink_to(q)
            with self.assertRaises(ValueError):
                p.publish(a, b"new", False)

    @unittest.skipUnless(os.getenv("OEAL_KAHSAY_PDF"), "authorized source absent")
    def test_source_bytes_links_tamper(self):
        q = Path(os.environ["OEAL_KAHSAY_PDF"])
        data = p.source(q)
        with self.assertRaises(ValueError):
            p.publish(q, b"new", False)
        with tempfile.TemporaryDirectory() as d:
            bad = Path(d).resolve() / "bad.pdf"
            bad.write_bytes(data[:-1] + bytes([data[-1] ^ 1]))
            with self.assertRaises(ValueError):
                p.source(bad)
            bad.unlink()
            bad.symlink_to(q.absolute())
            with self.assertRaises(ValueError):
                p.source(bad)

    @unittest.skipUnless(os.getenv("OEAL_KAHSAY_PDF"), "authorized source absent")
    @unittest.skipUnless(importlib.util.find_spec("fitz"), "optional PyMuPDF absent")
    def test_actual_source_table_and_plot(self):
        r = p.audit(os.environ["OEAL_KAHSAY_PDF"])
        self.assertEqual(len(r["source_rows"]), 30)
        self.assertEqual(len(r["source_Fig7_boxplots"]), 4)
        for b, v in zip(r["source_Fig7_boxplots"], (27, 120, -0.05, -0.005), strict=True):
            self.assertLessEqual(b["source_red_stroke_value_interval"][0], v)
            self.assertGreaterEqual(b["source_red_stroke_value_interval"][1], v)
            self.assertLessEqual(b["visible_stroke_max_height_px"], 6)
        self.assertFalse(r["source_plot_stroke_is_run_variance"])
        self.assertEqual(r["source_raw_optimizer_runs_recovered"], 0)
        self.assertFalse(r["author_optimizer_replay"])
        self.assertFalse(r["hardware_acceptance"])
        self.assertFalse(r["full_paper_acceptance"])

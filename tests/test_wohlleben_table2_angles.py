"""Wohlleben source Table2 same-condition angle diagnostics."""

import importlib.util
import json
import os
import tempfile
import unittest
from pathlib import Path

import numpy as np

from benchmarks import wohlleben_table2_angles as run


class WohllebenTable2Tests(unittest.TestCase):
    def test_arithmetic_negative_and_vertical_support(self):
        pts = np.array([[0.0, 0.0], [1.0, 1.0], [1.0, 2.0], [2.0, 3.0]])
        self.assertEqual(run.intersections(pts, 1.0), (1.0, 2.0))
        self.assertEqual(run.intersections(pts, 1.5), (2.5, 2.5))
        with self.assertRaises(ValueError):
            run.intersections(pts, 2.1)
        m = run.summarize_errors(
            np.array([0.0, 1.0]), np.array([[0.0, 0.0], [0.0, 2.0], [0.0, 1.0]])
        )
        self.assertEqual(m["endpoint_absolute_mean_rad"], 0.0)
        self.assertAlmostEqual(m["endpoint_mean_absolute_rad"], 2 / 3)
        self.assertGreater(m["pooled_RMSE_rad"], m["mean_rep_RMSE_rad"])

    @unittest.skipUnless(
        os.getenv("OEAL_WOHLLEBEN_ROOT") and importlib.util.find_spec("fitz"),
        "private exact source and optional PyMuPDF required",
    )
    def test_exact_source_metrics(self):
        r = run.run(Path(os.environ["OEAL_WOHLLEBEN_ROOT"]).absolute())
        self.assertEqual(len(r["cases"]), 8)
        self.assertFalse(r["source_membership_verified"])
        self.assertFalse(r["original_GPR_verified"])
        self.assertFalse(r["hardware_acceptance"])
        self.assertFalse(r["original_scientific_acceptance"])
        self.assertEqual(
            sum(
                x["rows"]
                for f in r["source_log_timing_and_schedule"].values()
                for g in f.values()
                for x in g
            ),
            149963,
        )
        for c in r["cases"]:
            d = c["source_display"]
            a = c["exact_raw_comparison"]
            self.assertLess(abs(c["table2_printed_RMSE_rad"] - d["mean_rep_RMSE_rad"]), 0.0003)
            self.assertTrue(all(x["mean_rep"] for x in d["Table2_in_display_intervals"]))
            self.assertGreater(d["pooled_RMSE_rad"], d["mean_rep_RMSE_rad"])
            self.assertEqual(a["grid_count"], 399 if c["test"] == "Stair" else 597)
            self.assertEqual(a["window_s"], [0.1, 39.9 if c["test"] == "Stair" else 59.7])
            v = a["variants"]
            for branch in v.values():
                self.assertEqual(len(branch["permutations"]), 6)
            h = v["honey_unwrapped_absolute"]
            self.assertLess(h["minimum_RMSE_rad"], 0.055)
            self.assertEqual(h["permutations"][0]["pooled_RMSE_rad"], h["minimum_RMSE_rad"])
            self.assertGreater(v["empty_unwrapped_absolute"]["minimum_RMSE_rad"], 15.0)
            self.assertGreater(v["honey_wrapped_wrong"]["minimum_RMSE_rad"], 20.0)
        self.assertFalse(
            r["cases"][2]["source_display"]["Table2_in_display_intervals"][0]["pooled"]
        )
        self.assertEqual(r["cases"][0]["text_printed_RMSE_rad"], 0.3236)
        self.assertEqual(r["cases"][0]["table2_printed_RMSE_rad"], 0.3237)
        self.assertLess(r["cases"][5]["source_display"]["endpoint_absolute_mean_rad"], 0.09)
        self.assertGreater(r["cases"][5]["source_display"]["endpoint_mean_absolute_rad"], 0.39)

    @unittest.skipUnless(
        os.getenv("OEAL_WOHLLEBEN_ROOT") and importlib.util.find_spec("fitz"),
        "private exact source and optional PyMuPDF required",
    )
    def test_atomic(self):
        source = Path(os.environ["OEAL_WOHLLEBEN_ROOT"]).absolute()
        with tempfile.TemporaryDirectory() as td:
            root = Path(td).resolve()
            p = root / "result.json"
            run.publish(source, p)
            raw = p.read_bytes()
            mtime = p.stat().st_mtime_ns
            run.publish(source, p, True)
            self.assertEqual(p.read_bytes(), raw)
            self.assertEqual(p.stat().st_mtime_ns, mtime)
            with self.assertRaises(FileExistsError):
                run.publish(source, p)
            self.assertEqual(json.loads(raw)["doi"], run.DOI)
            p.write_bytes(raw + b" ")
            with self.assertRaises(ValueError):
                run.publish(source, p, True)
            link = root / "source-link"
            link.symlink_to(source, target_is_directory=True)
            with self.assertRaises(ValueError):
                run.run(link)
            with self.assertRaises(ValueError):
                run.publish(source, source / "not-created.json")
            self.assertFalse(any(x.name.startswith(".wohlleben") for x in root.iterdir()))

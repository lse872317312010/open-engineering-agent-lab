"""Missing matrix identity, epoch, publication and optional source checks."""

import importlib.util
import json
import os
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

from benchmarks import li_acsmdo_mismatch_completion as m

PDF = os.environ.get("OEAL_LI_MISMATCH_PDF")
PRIOR = os.environ.get("OEAL_LI_MISMATCH_PRIOR")
RESULT = os.environ.get("OEAL_LI_MISMATCH_RESULT")
EXPECTED = "ea7ee451f3bb14a0c1c5492a308b48588c8a175b001974f07b85d3f9a804dfa1"


class MismatchTests(unittest.TestCase):
    def test_inventory(self):
        self.assertEqual(len(m.NEW), 21)
        self.assertEqual(len(m.OLD), 6)
        self.assertEqual(set(m.NEW) | set(m.OLD), set(m.ALL))
        self.assertFalse(set(m.NEW) & set(m.OLD))

    def test_pin_refuses_wrong_and_link(self):
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / "original"
            f.write_bytes(b"abc")
            self.assertEqual(m.file_pin(f, 3, m.sha(b"abc")), b"abc")
            with self.assertRaises(ValueError):
                m.file_pin(f, 3, m.sha(b"xyz"))
            link = Path(d) / "link"
            link.symlink_to(f)
            with self.assertRaises(ValueError):
                m.file_pin(link, 3, m.sha(b"abc"))

    def test_publish_exclusive_and_no_partial(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "out.json"
            a = SimpleNamespace(output=p)
            with self.assertRaises(ValueError):
                m.publish(a, lambda: {"x": float("nan")})
            self.assertFalse(p.exists())
            m.publish(a, lambda: {"x": 1})
            with self.assertRaises(FileExistsError):
                m.publish(a, lambda: {"x": 2})
            self.assertEqual(json.loads(p.read_text()), {"x": 1})
            p.unlink()
            p.symlink_to(Path(d) / "missing")
            with self.assertRaises(FileExistsError):
                m.publish(a, lambda: {"x": 2})
            self.assertTrue(p.is_symlink())

    def test_publish_parent_race(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "parent"
            p.mkdir()
            old = Path(d) / "old"

            def race():
                p.rename(old)
                p.mkdir()
                return {"x": 1}

            with self.assertRaises(ValueError):
                m.publish(SimpleNamespace(output=p / "out"), race)
            self.assertEqual(list(p.iterdir()), [])
            self.assertEqual(list(old.iterdir()), [])

    @unittest.skipUnless(PDF and PRIOR, "exact operator-local source and prior required")
    def test_source_prior_short_actual(self):
        self.assertEqual(len(m.check_inputs(PDF, PRIOR)), 6)
        row = m.run_case_at(0, PDF, PRIOR, steps=20)
        self.assertEqual(row["result"]["ticks"], 20)
        self.assertNotIn("sparse_trace", row["result"])
        with self.assertRaises(ValueError):
            m.run_case_at(21, PDF, PRIOR, steps=20)

    @unittest.skipUnless(PDF and importlib.util.find_spec("fitz"), "exact source and PyMuPDF")
    def test_original_figure(self):
        rows = m.figure_source(PDF)
        self.assertEqual(len(rows), 72)
        for row in rows:
            key = (row["case"], row["mode"])
            if key in m.SOURCE_TABLE:
                label = m.SOURCE_TABLE[key][0 if row["metric"] == "joint_rmse_A" else 1]
                self.assertLessEqual(row["display_interval"][0], label)
                self.assertGreaterEqual(row["display_interval"][1], label)

    @unittest.skipUnless(RESULT, "exact local aggregate required")
    def test_actual_aggregate(self):
        z = json.loads(m.file_pin(RESULT, 88455, EXPECTED))
        self.assertEqual(len(z["cases"]), 27)
        self.assertEqual(sum(r["origin"] == "new actual run" for r in z["cases"]), 21)
        self.assertTrue(all(r["ticks"] == 60000 for r in z["cases"]))
        self.assertTrue(all("sparse_trace" not in r for r in z["cases"]))
        rmse = [
            r
            for r in z["source_fig7"]
            if r["metric"] == "joint_rmse_A" and r["native_10us"] is not None
        ]
        thd = [
            r
            for r in z["source_fig7"]
            if r["metric"] == "phaseA_thd_percent" and r["native_10us"] is not None
        ]
        self.assertEqual(sum(r["in_display_10us"] for r in rmse), 27)
        self.assertEqual(sum(r["in_display_20us"] for r in rmse), 0)
        self.assertEqual(sum(r["in_display_10us"] for r in thd), 12)
        self.assertEqual(sum(r["in_display_20us"] for r in thd), 12)
        self.assertFalse(z["full_acceptance"])
        self.assertFalse(z["independent_hardware"])

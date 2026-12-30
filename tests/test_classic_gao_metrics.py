"""Gao Fig7 actual source and portable conditional metric checks."""

import importlib.util
import os
import tempfile
import unittest
from pathlib import Path

from benchmarks import classic_gao_metrics as p


class GaoMetricTests(unittest.TestCase):
    def test_conventional_same_dataset_negative(self):
        r = p.table_audit()
        self.assertEqual(len(r["table3"]), 3)
        self.assertFalse(r["standard_shared_dataset_compatible"])
        self.assertGreater(r["conditional_residual_factor_rounding_interval"][0], 6)
        self.assertAlmostEqual(r["conditional_residual_factor_ratio"], 6.2075664692434485)
        self.assertEqual(r["standard_shared_dataset_min_n"], 10)

    def test_publish_no_overwrite_or_links(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d).resolve()
            target = root / "result.json"
            p.publish(target, b"original")
            p.publish(target, b"original", True)
            with self.assertRaises(ValueError):
                p.publish(target, b"new")
            with self.assertRaises(ValueError):
                p.publish(target, b"modified", True)
            self.assertEqual(target.read_bytes(), b"original")
            link = root / "linked.json"
            link.symlink_to(target)
            for verify in (False, True):
                with self.assertRaises(ValueError):
                    p.publish(link, b"original", verify)
            dirlink = root / "linked-dir"
            dirlink.symlink_to(root, target_is_directory=True)
            with self.assertRaises(ValueError):
                p.publish(dirlink / "new.json", b"new")
            self.assertFalse((root / "new.json").exists())

    def test_reported_condition_native_decimal(self):
        r = p.operating_point()
        self.assertLess(r["native_reference_gap"], 1e-10)
        self.assertAlmostEqual(r["native_friction_permille"], 333.586680314215)
        self.assertEqual(round(r["native_friction_permille"]), 334)
        self.assertLess(r["conditional_efficiency_percent"], 58)

    @unittest.skipUnless(os.getenv("OEAL_GAO_PDF"), "authorized source PDF absent")
    def test_exact_source_identity_and_tamper(self):
        q = Path(os.environ["OEAL_GAO_PDF"])
        raw = p.source(q)
        with self.assertRaises(ValueError):
            p.publish(q, b"cannot overwrite source PDF")
        self.assertEqual(p.source(q), raw)
        with tempfile.TemporaryDirectory() as d:
            w = Path(d).resolve() / "bad.pdf"
            w.write_bytes(raw[:-1] + bytes([raw[-1] ^ 1]))
            with self.assertRaises(ValueError):
                p.source(w)
            w.unlink()
            w.symlink_to(q.absolute())
            with self.assertRaises(ValueError):
                p.source(w)

    @unittest.skipUnless(os.getenv("OEAL_GAO_PDF"), "authorized source PDF absent")
    @unittest.skipUnless(importlib.util.find_spec("fitz"), "optional PyMuPDF absent")
    def test_actual_six_bars(self):
        r = p.audit(os.environ["OEAL_GAO_PDF"])
        self.assertEqual(len(r["fig7"]), 6)
        self.assertTrue(all(v["compatible"] for v in r["fig7"]))
        self.assertFalse(r["author_model_statistics_recomputed_from_raw"])
        self.assertFalse(r["full_paper_acceptance"])
        self.assertFalse(r["hardware_acceptance"])
        self.assertEqual(r["source_raw_data_rows"], 0)

"""Source comparator identity checks; real asset test opt-in."""
import importlib.util
import os
import shutil
import tempfile
import unittest
from pathlib import Path

from benchmarks import oltem_comparator_profiles as m

LOCAL = all(os.getenv(k) for k in ("OEAL_OLTEM_PDF", "OEAL_OLTEM_DATA", "OEAL_OLTEM_PRIOR"))
PARSER = bool(importlib.util.find_spec("PIL")) and bool(shutil.which("pdfimages"))


class OLTEMComparatorProfileTests(unittest.TestCase):
    def test_exact_and_no_clobber(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d).resolve() / "result"
            m.publish(p, b"reviewed", False)
            m.publish(p, b"reviewed", True)
            with self.assertRaises(ValueError):
                m.publish(p, b"replacement", False)
            with self.assertRaises(ValueError):
                m.publish(p, b"tamper", True)
            with self.assertRaises(ValueError):
                m.exact(p, len(b"reviewed"), "0"*64)
            link = p.with_name("link")
            link.symlink_to(p)
            with self.assertRaises(ValueError):
                m.exact(link, len(b"reviewed"), m.sha(b"reviewed"))
            with self.assertRaises(ValueError):
                m.publish(link, b"reviewed", True)
            self.assertEqual(p.read_bytes(), b"reviewed")

    @unittest.skipUnless(LOCAL and PARSER, "exact local assets and optional Pillow/Poppler")
    def test_actual_source(self):
        r = m.analyze(
            os.environ["OEAL_OLTEM_PDF"], os.environ["OEAL_OLTEM_DATA"],
            os.environ["OEAL_OLTEM_PRIOR"],
        )
        self.assertEqual(r["all_profile_count"], 69)
        self.assertEqual(r["all_sample_count"], 1330816)
        self.assertEqual(r["prior_fig12_profiles"], [60, 62, 74])
        for f in r["source_comparator_results"]:
            self.assertEqual(f["candidate_profiles"], [60, 62, 74])
            self.assertTrue(f["matches_prior_fig12_candidates"])
            self.assertEqual(f["table3_scalar_matches"], [True]*8)
            for s in f["source_figure_segments"]:
                self.assertEqual(s["variant_count"], 27)
                self.assertGreater(s["pm_min_runner_margin_C"], 4.0)
                self.assertGreater(s["stator_min_runner_margin_C"], 5.0)
                self.assertGreaterEqual(min(s["visible_columns_min"]), 40)
        self.assertEqual(r["source_comparator_results"][-1]["max_abs_pm_printed_unit"], "C2")
        for k in (
            "author_training_split_known", "author_weights_available",
            "exact_source_samples_or_metric_aperture_verified",
            "full_paper_acceptance", "hardware_acceptance",
        ):
            self.assertIs(r[k], False)

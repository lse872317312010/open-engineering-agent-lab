"""Strict local Yuan Fig13 aggregate loader; source PDF required but not parser."""

import copy
import os
import tempfile
import unittest
from pathlib import Path

from benchmarks.paper_inventory import inventory
from oeal.paper_experiments import catalog, load_manifest
from tools.workbench import paper_yuan_source_spectrum_evidence as p


def rows():
    return (
        next(v for v in inventory()[0] if v["doi"] == p.DOI),
        next(v for v in load_manifest()["entries"] if v["doi"] == p.DOI),
    )


LOCAL = bool(os.getenv("OEAL_YUAN_PDF") and os.getenv("OEAL_YUAN_SPECTRUM_RESULT"))


class YuanSpectrumPanelTests(unittest.TestCase):
    def test_raw_binding(self):
        h, c = rows()
        p._bind(h, c)
        with self.assertRaises(ValueError):
            p._bind(h, next(v for v in catalog()["entries"] if v["doi"] == p.DOI))
        with self.assertRaises(ValueError):
            p.load_yuan_spectrum_projection("missing", "0" * 64, "missing", h, c)
        h["group"] = "B"
        with self.assertRaises(ValueError):
            p._bind(h, c)

    @unittest.skipUnless(LOCAL, "reviewed operator-local source/result absent")
    def test_exact_display_and_negatives(self):
        h, c = rows()
        src = Path(os.environ["OEAL_YUAN_PDF"]).absolute()
        res = Path(os.environ["OEAL_YUAN_SPECTRUM_RESULT"]).absolute()
        v = p.load_yuan_spectrum_projection(res, p.RESULT_SHA, src, h, c)
        text = p.render_local_yuan_spectrum(v)
        self.assertEqual(text, p.render_local_yuan_spectrum(v))
        for s in (
            "Fig.12",
            "84个",
            "62/22",
            "70/14",
            "63/21",
            "71/13",
            "72Hz",
            "60Hz",
            "21/3/18/25",
            "25/1/23/18",
            "21/3/21/22",
            "660Hz",
            "THD",
            p.RESULT_SHA,
        ):
            self.assertIn(s, text)
        for s in (str(src), str(res), "<script", "file://", "data:image"):
            self.assertNotIn(s, text)
        for k, val in (
            ("source_fft_window_known", True),
            ("source_normalization_denominator_known", True),
            ("source_absolute_spectrum_recovered", True),
            ("source_THD_recovered", True),
            ("full_paper_acceptance", True),
            ("hardware_acceptance", True),
        ):
            r = copy.deepcopy(v["report"])
            r[k] = val
            with self.subTest(key=k), self.assertRaises(ValueError):
                p._validate(r)
        r = copy.deepcopy(v["report"])
        r["source_normalized_bin_comparisons"][-1]["display_comparison_counts"]["higher"] = 0
        with self.assertRaises(ValueError):
            p._validate(r)
        r = copy.deepcopy(v["report"])
        r["selected_source_display_bins"][0]["variants"] = 8
        with self.assertRaises(ValueError):
            p._validate(r)

    @unittest.skipUnless(LOCAL, "reviewed operator-local source/result absent")
    def test_tamper_links_missing(self):
        h, c = rows()
        src = Path(os.environ["OEAL_YUAN_PDF"]).absolute()
        res = Path(os.environ["OEAL_YUAN_SPECTRUM_RESULT"]).absolute()
        with tempfile.TemporaryDirectory() as d:
            root = Path(d).resolve()
            q = root / "result.json"
            q.write_bytes(res.read_bytes() + b" ")
            with self.assertRaises(ValueError):
                p.load_yuan_spectrum_projection(q, p.RESULT_SHA, src, h, c)
            q.write_bytes(res.read_bytes())
            bad = root / "bad.pdf"
            raw = src.read_bytes()
            bad.write_bytes(raw[:-1] + bytes([raw[-1] ^ 1]))
            for wrong in (bad, root / "missing.pdf"):
                with self.assertRaises(ValueError):
                    p.load_yuan_spectrum_projection(q, p.RESULT_SHA, wrong, h, c)
            for link, target in ((root / "linked.pdf", src), (root / "linked.json", q)):
                link.symlink_to(target)
            with self.assertRaises(ValueError):
                p.load_yuan_spectrum_projection(q, p.RESULT_SHA, root / "linked.pdf", h, c)
            with self.assertRaises(ValueError):
                p.load_yuan_spectrum_projection(root / "linked.json", p.RESULT_SHA, src, h, c)

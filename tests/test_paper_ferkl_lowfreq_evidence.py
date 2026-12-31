"""Private opt-in Ferkl numeric panel without model replay."""
import copy
import os
import re
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from oeal.paper_experiments import catalog, load_manifest
from tools.workbench import paper_ferkl_lowfreq_evidence as w
from tools.workbench.paper_experiments import render_catalog

RESULT = os.getenv("OEAL_FERKL_LOWFREQ_RESULT")
INDEX = r'<section class="panel" aria-label="前沿按论文核验范围"[^>]*>.*?</section>'


class FerklPanel(unittest.TestCase):
    def test_default_and_invalid(self):
        c = catalog()
        with patch.object(w, "load_ferkl_lowfreq_projection", side_effect=AssertionError):
            page = render_catalog(c, include_historical=True, frontier_evidence_index=True)
        self.assertEqual(re.sub(INDEX, "", page), render_catalog(c, include_historical=True))
        for opt in (("a",), ("a", "b", "c"), ("a", "")):
            with self.assertRaises(ValueError):
                render_catalog(c, ferkl_lowfreq_evidence=opt)
        row = next(x for x in c["entries"] if x["doi"] == w.DOI)
        raw = next(x for x in load_manifest()["entries"] if x["doi"] == w.DOI)
        for forged_row, forged_manifest in ((dict(row, label="forged"), raw),
                                            (row, dict(raw, scope="forged"))):
            with self.assertRaises(ValueError):
                w.load_ferkl_lowfreq_projection(
                    "missing", w.RESULT_SHA, forged_row, forged_manifest)
        forged = copy.deepcopy(c)
        next(x for x in forged["entries"] if x["doi"] == w.DOI)["gates"]["native"] = "pass"
        with self.assertRaises(ValueError):
            render_catalog(forged, ferkl_lowfreq_evidence=("a", w.RESULT_SHA))

    @unittest.skipUnless(RESULT, "exact reviewed result")
    def test_actual_scope(self):
        c = catalog()
        opts = dict(ferkl_lowfreq_evidence=(RESULT, w.RESULT_SHA), include_historical=True)
        with patch("benchmarks.ferkl_lowfreq_source.run", side_effect=AssertionError), patch(
                "benchmarks.ferkl_preload_frf.run", side_effect=AssertionError):
            noindex = render_catalog(c, **opts)
            page = render_catalog(c, frontier_evidence_index=True, **opts)
        self.assertEqual(re.sub(INDEX, "", page), noindex)
        self.assertEqual(page.count('data-historical-gate="'), 240)
        self.assertEqual(page.count('data-frontier-index-doi="'), 91)
        self.assertEqual(page.count('data-frontier-unknown="1"'), 544)
        self.assertEqual(page.count('data-frontier-scoped="1"'), 2)
        for item in ("1/2 Hz全部不重叠", "电流/预紧环仍启用", "误用总力矩分母",
                     "51.79,326.78", "未核验PDF原件字节", "不推断作者错误"):
            self.assertIn(item, page)
        row = re.search(rf'<tr data-frontier-index-doi="{re.escape(w.DOI)}">(.*?)</tr>', page)
        self.assertIsNotNone(row)
        for gate in ("algorithm", "native", "publication", "hardware"):
            self.assertIn(f'<td data-frontier-dimension="{gate}"><span data-frontier-unknown="1">',
                          row.group(1))
        self.assertNotIn(RESULT, page)
        with tempfile.TemporaryDirectory() as temp:
            bad = Path(temp) / "bad.json"
            bad.write_bytes(Path(RESULT).read_bytes() + b" ")
            for opt in ((str(bad), w.RESULT_SHA), (RESULT, "0"*64)):
                with self.assertRaises(ValueError):
                    render_catalog(c, ferkl_lowfreq_evidence=opt)
            if hasattr(os, "symlink"):
                link = Path(temp) / "link.json"
                link.symlink_to(Path(RESULT).absolute())
                with self.assertRaises(ValueError):
                    render_catalog(c, ferkl_lowfreq_evidence=(link, w.RESULT_SHA))

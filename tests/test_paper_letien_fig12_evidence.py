"""Exact historic archive Fig12 opt-in renderer; never execute prior source."""
import copy
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from oeal.paper_experiments import catalog, load_manifest
from tools.workbench import paper_letien_fig12_evidence as w
from tools.workbench.paper_experiments import render_catalog

ARCHIVE = os.getenv("OEAL_LETIEN_FIG12_ARCHIVE")


class LeTienPanel(unittest.TestCase):
    def test_default_and_wrong_identity(self):
        c = catalog()
        with patch.object(w, "load_letien_fig12_projection", side_effect=AssertionError):
            page = render_catalog(c, include_historical=True)
        self.assertNotIn('data-local-evidence="letien-fig12"', page)
        for opt in (("a",), ("a", "b", "c"), ("a", "")):
            with self.assertRaises(ValueError):
                render_catalog(c, letien_fig12_evidence=opt)
        row = next(x for x in c["entries"] if x["doi"] == w.DOI)
        raw = next(x for x in load_manifest()["entries"] if x["doi"] == w.DOI)
        for fr, fm in ((dict(row, label="forged"), raw),(row,dict(raw,scope="forged"))):
            with self.assertRaises(ValueError):
                w.load_letien_fig12_projection("missing",w.ARCHIVE_SHA,fr,fm)
        forged = copy.deepcopy(c)
        next(x for x in forged["entries"] if x["doi"] == w.DOI)["gates"]["native"]="pass"
        with self.assertRaises(ValueError):
            render_catalog(forged,letien_fig12_evidence=("missing",w.ARCHIVE_SHA))

    @unittest.skipUnless(ARCHIVE, "exact reviewed archive")
    def test_actual_scope(self):
        c = catalog()
        with patch("benchmarks.classic_letien_fig12.run",side_effect=AssertionError):
            page = render_catalog(c,include_historical=True,
                                  letien_fig12_evidence=(ARCHIVE,w.ARCHIVE_SHA))
        self.assertIn('data-local-evidence="letien-fig12"',page)
        self.assertEqual(page.count('data-historical-gate="'),240)
        self.assertIn("7/7观察器RMS显示区间低于无补偿",page)
        self.assertIn("轴2、3",page)
        self.assertIn("PDF原件字节本次未重新取得或核验",page)
        self.assertIn("终点极限环",page)
        self.assertNotIn(ARCHIVE,page)
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"bad.zip"
            p.write_bytes(Path(ARCHIVE).read_bytes()+b" ")
            link=Path(d)/"link.zip"
            link.symlink_to(Path(ARCHIVE).absolute())
            for opt in ((p,w.ARCHIVE_SHA),(link,w.ARCHIVE_SHA),(ARCHIVE,"0"*64)):
                with self.assertRaises(ValueError):
                    render_catalog(c,letien_fig12_evidence=opt)

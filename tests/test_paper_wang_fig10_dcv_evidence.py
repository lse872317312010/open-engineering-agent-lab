import copy
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from benchmarks.paper_inventory import inventory
from oeal.paper_experiments import catalog, load_manifest
from tools.workbench import paper_wang_fig10_dcv_evidence as w
from tools.workbench import paper_wang_fig10_signed_evidence as old
from tools.workbench.paper_experiments import render_catalog

RESULT = os.getenv("OEAL_WANG_DCV_RESULT")
PDF = os.getenv("OEAL_WANG_DCV_PDF")
PRIOR = os.getenv("OEAL_WANG_FIG10_RESULT")
TOKEN = '<section class="local-paper-evidence" data-local-evidence="wang-fig10-dcv">'


class WangDCVPanel(unittest.TestCase):
    def test_default_and_invalid(self):
        c = catalog()
        with patch.object(w, "load_wang_fig10_dcv_projection", side_effect=AssertionError):
            self.assertNotIn(TOKEN, render_catalog(c, include_historical=True))
        for opt in (("a",), ("a", w.RESULT_SHA), ("a", "b", "c")):
            with self.assertRaises(ValueError):
                render_catalog(c, wang_fig10_dcv_evidence=opt)
        forged = copy.deepcopy(c)
        next(r for r in forged["entries"] if r["doi"] == w.DOI)["remaining_gate"] = "forged"
        with self.assertRaises(ValueError):
            render_catalog(
                forged, include_historical=True, wang_fig10_dcv_evidence=("a", w.RESULT_SHA, "b")
            )

    @unittest.skipUnless(RESULT and PDF and PRIOR, "exact source plus both reviewed aggregates")
    def test_actual_preserves_old(self):
        c = catalog()
        opts = dict(include_historical=True, frontier_evidence_index=True,
                    wang_fig10_signed_evidence=(PRIOR, old.RESULT_SHA, PDF))
        before = render_catalog(c, **opts)
        with patch("builtins.__import__", wraps=__import__) as imported:
            after = render_catalog(c, wang_fig10_dcv_evidence=(RESULT, w.RESULT_SHA, PDF), **opts)
            self.assertFalse(any(x.args and x.args[0] == "fitz" for x in imported.call_args_list))
        a = after.index(TOKEN)
        z = after.index("</section>", a) + len("</section>")
        self.assertEqual(after[:a] + after[z:], before)
        self.assertEqual(after.count('data-historical-gate="'), 240)
        self.assertEqual(after.count('data-frontier-unknown="1"'), 546)
        for label in ("25/27窄", "26/27宽", "轴顶截断", "不从图线拟合", "−3.010597dB"):
            self.assertIn(label, after[a:z])
        for p in (RESULT, PDF, PRIOR, "file://", "<img", "<svg"):
            self.assertNotIn(p, after[a:z])
        hist = next(r for r in inventory()[0] if r["doi"] == w.DOI)
        row = catalog(doi=w.DOI)["entries"][0]
        raw = next(r for r in load_manifest()["entries"] if r["doi"] == w.DOI)
        with tempfile.TemporaryDirectory() as d:
            q = Path(d) / "result.json"
            q.write_bytes(Path(RESULT).read_bytes() + b" ")
            with self.assertRaises(ValueError):
                w.load_wang_fig10_dcv_projection(q, w.RESULT_SHA, PDF, hist, row, raw)
            q.unlink()
            q.symlink_to(Path(RESULT))
            with self.assertRaises(ValueError):
                w.load_wang_fig10_dcv_projection(q, w.RESULT_SHA, PDF, hist, row, raw)
            p = Path(d) / "paper.pdf"
            p.write_bytes(Path(PDF).read_bytes() + b" ")
            with self.assertRaises(ValueError):
                w.load_wang_fig10_dcv_projection(RESULT, w.RESULT_SHA, p, hist, row, raw)
            p.unlink()
            p.symlink_to(Path(PDF))
            with self.assertRaises(ValueError):
                w.load_wang_fig10_dcv_projection(RESULT, w.RESULT_SHA, p, hist, row, raw)
        with self.assertRaises(ValueError):
            w.load_wang_fig10_dcv_projection(RESULT, "0"*64, PDF, hist, row, raw)
        for h, c, m in (
            (dict(hist, next_gate="forged"), row, raw),
            (hist, dict(row, remaining_gate="forged"), raw),
            (hist, row, dict(raw, remaining_gate="forged")),
        ):
            with self.assertRaises(ValueError):
                w.load_wang_fig10_dcv_projection(RESULT, w.RESULT_SHA, PDF, h, c, m)

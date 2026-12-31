"""Exact local source and aggregate guards, no replay."""

import os
import re
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from benchmarks.paper_inventory import classic_inventory
from oeal.paper_experiments import catalog, load_manifest
from tools.workbench import paper_gao_fig3a_temperature_evidence as w
from tools.workbench import paper_gao_metrics_evidence as old
from tools.workbench.paper_experiments import render_catalog

PDF = os.getenv("OEAL_GAO_FIG3A_PDF")
RESULT = os.getenv("OEAL_GAO_FIG3A_RESULT")


def arts(page):
    return {
        x[1]: x[0]
        for x in re.finditer(r'<article\b[^>]*id="([^"]+)"[^>]*>.*?</article>', page, re.S)
    }


class Fig3APanel(unittest.TestCase):
    def test_row_and_partial(self):
        c = catalog()
        with patch.object(w, "load_gao_fig3a_temperature_projection", side_effect=AssertionError):
            page = render_catalog(c, include_historical=True)
        self.assertNotIn('data-local-evidence="gao-fig3a-temperature"', page)
        for opt in (("x",), ("x", "y", ""), ("x", "y", "z", "w")):
            with self.assertRaises(ValueError):
                render_catalog(c, include_historical=True, gao_fig3a_temperature_evidence=opt)
        row = next(x for x in c["entries"] if x["doi"] == w.DOI)
        raw = next(x for x in load_manifest()["entries"] if x["doi"] == w.DOI)
        hist = next(x for x in classic_inventory()[0] if x["id"] == "6.2")
        for a, b, d in (
            (dict(row, label="forged"), raw, hist),
            (row, dict(raw, scope="forged"), hist),
            (row, raw, dict(hist, hardware_gate="pass")),
        ):
            with self.assertRaises(ValueError):
                w.load_gao_fig3a_temperature_projection("x", w.RESULT_SHA, "x", a, b, d)

    @unittest.skipUnless(PDF and RESULT, "exact private source and result")
    def test_actual(self):
        c = catalog()
        opts = dict(include_historical=True, frontier_evidence_index=True)
        before = render_catalog(c, **opts)
        with (
            patch.object(w.b, "run", side_effect=AssertionError),
            patch.object(w.b, "marker_objects", side_effect=AssertionError),
        ):
            page = render_catalog(
                c, gao_fig3a_temperature_evidence=(RESULT, w.RESULT_SHA, PDF), **opts
            )
        tag = '<section class="local-paper-evidence" data-local-evidence="gao-fig3a-temperature">'
        i = page.index(tag)
        j = page.index("</section>", i) + len("</section>")
        self.assertEqual(arts(page[:i] + page[j:]), arts(before))
        for word in ("492", "480", "12个", "2.127657", "9.512808", "3.116", "额定Nm", "独立留出"):
            self.assertIn(word, page[i:j])
        for marker in ("data-historical-gate=", "data-frontier-unknown="):
            self.assertEqual(page.count(marker), before.count(marker))
        self.assertNotIn(PDF, page[i:j])
        self.assertNotIn(RESULT, page[i:j])
        with (
            patch.object(old, "load_gao_metric_projection", return_value={}),
            patch.object(old, "render_local_gao_metric", return_value="<section>prior</section>"),
        ):
            combined = render_catalog(
                c,
                gao_metric_evidence=("x", "y", "z"),
                gao_fig3a_temperature_evidence=(RESULT, w.RESULT_SHA, PDF),
                **opts,
            )
        self.assertIn("<section>prior</section>" + tag, combined)
        with tempfile.TemporaryDirectory() as d:
            q = Path(d) / "tampered"
            for i, src in ((0, RESULT), (2, PDF)):
                pristine = Path(src).read_bytes()
                q.write_bytes(pristine[:-1] + bytes([pristine[-1] ^ 1]))
                opt = [RESULT, w.RESULT_SHA, PDF]
                opt[i] = q
                with self.assertRaises(ValueError):
                    render_catalog(c, include_historical=True, gao_fig3a_temperature_evidence=opt)
                q.unlink()
                q.symlink_to(Path(src).absolute())
                with self.assertRaises(ValueError):
                    render_catalog(c, include_historical=True, gao_fig3a_temperature_evidence=opt)
                q.unlink()
                self.assertEqual(Path(src).read_bytes(), pristine)

"""Historical exact aggregate, admission and additive old evidence checks."""

import os
import re
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from benchmarks.paper_inventory import inventory
from oeal.paper_experiments import catalog
from tools.workbench import paper_zhang_ipf_sampled_gain_evidence as w
from tools.workbench import paper_zhang_ipf_source_lock_evidence as old
from tools.workbench.paper_experiments import render_catalog

RESULT = os.getenv("OEAL_ZHANG_IPF_SAMPLED_RESULT")


def row():
    return next(q for q in inventory()[0] if q["doi"] == w.DOI)


def articles(page):
    return {
        m[1]: m[0]
        for m in re.finditer(r'<article\b[^>]*id="([^"]+)"[^>]*>.*?</article>', page, re.S)
    }


class SampledGainPanel(unittest.TestCase):
    def test_source_guard_and_default(self):
        c = catalog()
        with patch.object(w, "load_zhang_ipf_sampled_gain_projection", side_effect=AssertionError):
            page = render_catalog(c, include_historical=True)
        self.assertNotIn('data-local-evidence="zhang-ipf-sampled-gain"', page)
        for option in (("x",), ("x", ""), ("a", "b", "c")):
            with self.assertRaises(ValueError):
                render_catalog(c, include_historical=True, zhang_ipf_sampled_gain_evidence=option)
        for changed in (dict(row(), title="forged"), dict(row(), hardware="pass")):
            with self.assertRaises(ValueError):
                w.load_zhang_ipf_sampled_gain_projection("missing", w.RESULT_SHA, changed)
        with self.assertRaises(ValueError):
            render_catalog(c, zhang_ipf_sampled_gain_evidence=("missing", w.RESULT_SHA))

    @unittest.skipUnless(RESULT, "exact reviewed result required")
    def test_actual(self):
        c = catalog()
        opts = dict(include_historical=True, frontier_evidence_index=True)
        before = render_catalog(c, **opts)
        with (
            patch.object(w.b, "run", side_effect=AssertionError),
            patch.object(w.b, "run_case", side_effect=AssertionError),
        ):
            page = render_catalog(c, zhang_ipf_sampled_gain_evidence=(RESULT, w.RESULT_SHA), **opts)
        tag = '<section class="local-paper-evidence" data-local-evidence="zhang-ipf-sampled-gain">'
        i = page.index(tag)
        j = page.index("</section>", i) + len("</section>")
        self.assertEqual(articles(page[:i] + page[j:]), articles(before))
        for phrase in ("54,000", "72,000", "未达到（30s末仍越界）", "1.641174", "0/6", "5ms"):
            self.assertIn(phrase, page[i:j])
        for marker in ("data-historical-gate=", "data-frontier-unknown="):
            self.assertEqual(page.count(marker), before.count(marker))
        self.assertNotIn(RESULT, page[i:j])
        # Prior PDF unavailable locally: test coexistence wiring only, no invented actual receipt.
        with (
            patch.object(old, "load_zhang_ipf_source_lock_projection", return_value={}),
            patch.object(
                old, "render_local_zhang_ipf_source_lock", return_value="<section>prior</section>"
            ),
        ):
            combined = render_catalog(
                c,
                zhang_ipf_source_lock_evidence=("a", "b", "c", "d"),
                zhang_ipf_sampled_gain_evidence=(RESULT, w.RESULT_SHA),
                **opts,
            )
        self.assertIn("<section>prior</section>" + tag, combined)
        with tempfile.TemporaryDirectory() as d:
            bad = Path(d) / "bad.json"
            bad.write_bytes(Path(RESULT).read_bytes() + b" ")
            link = Path(d) / "link.json"
            link.symlink_to(Path(RESULT).absolute())
            for option in ((bad, w.RESULT_SHA), (link, w.RESULT_SHA), (RESULT, "0" * 64)):
                with self.assertRaises(ValueError):
                    render_catalog(
                        c, include_historical=True, zhang_ipf_sampled_gain_evidence=option
                    )

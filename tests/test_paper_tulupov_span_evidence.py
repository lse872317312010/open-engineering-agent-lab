"""Opt-in Decimal source scope, old Tulupov panel preserved."""
import copy
import os
import re
import unittest
from unittest.mock import patch

from oeal.paper_experiments import catalog
from tools.workbench import paper_tulupov_span_evidence as w
from tools.workbench.paper_experiments import render_catalog

SOURCE = os.getenv("OEAL_TULUPOV_SPAN_SOURCE")
PRIOR = os.getenv("OEAL_TULUPOV_SPAN_PRIOR")
RESULT = os.getenv("OEAL_TULUPOV_SPAN_RESULT")
INDEX = r'<section class="panel" aria-label="前沿按论文核验范围"[^>]*>.*?</section>'


class TulupovSpanPanel(unittest.TestCase):
    def test_default_and_invalid(self):
        c = catalog()
        with patch.object(w, "load_tulupov_span_projection", side_effect=AssertionError):
            page = render_catalog(c, include_historical=True, frontier_evidence_index=True)
        self.assertEqual(re.sub(INDEX, "", page), render_catalog(c, include_historical=True))
        self.assertEqual(page.count('data-frontier-unknown="1"'), 546)
        for opt in (("a",), ("a","b","c","d"), ("a",w.RESULT_SHA,"c","")):
            with self.assertRaises(ValueError):
                render_catalog(c,tulupov_span_evidence=opt)
        forged = copy.deepcopy(c)
        next(r for r in forged["entries"] if r["doi"] == w.DOI)["gates"]["native"]="pass"
        with self.assertRaises(ValueError):
            render_catalog(forged,tulupov_span_evidence=("a",w.RESULT_SHA,"c","d"))

    @unittest.skipUnless(SOURCE and PRIOR and RESULT, "exact reviewed source/results")
    def test_actual_scopes(self):
        c = catalog()
        opts = dict(tulupov_span_evidence=(RESULT,w.RESULT_SHA,SOURCE,PRIOR),
                    include_historical=True)
        with patch("benchmarks.tulupov_span_diagnostic.diagnostic",side_effect=AssertionError):
            noindex = render_catalog(c,**opts)
            page = render_catalog(c,frontier_evidence_index=True,**opts)
            old = render_catalog(c,tulupov_cross_machine_evidence=(PRIOR,w.b.PRIOR_SHA,SOURCE),
                                 include_historical=True)
            both = render_catalog(c,**opts,frontier_evidence_index=True,
                                  tulupov_cross_machine_evidence=(PRIOR,w.b.PRIOR_SHA,SOURCE))
        self.assertEqual(re.sub(INDEX,"",page),noindex)
        self.assertEqual(page.count('data-historical-gate="'),240)
        self.assertEqual(page.count('data-frontier-index-doi="'),91)
        self.assertEqual(page.count('data-frontier-unknown="1"'),544)
        self.assertEqual(page.count('data-frontier-scoped="1"'),2)
        self.assertEqual(both.count('data-frontier-unknown="1"'),543)
        token='<section class="local-paper-evidence" data-local-evidence="tulupov-span-diagnostic">'
        a=both.index(token)
        z=both.index("</section>",a)+len("</section>")
        self.assertEqual(re.sub(INDEX,"",both[:a]+both[z:]),old)
        self.assertIn("非源已证实的唯一分母",page)
        self.assertIn("保留原失败",page)
        for s in (SOURCE,PRIOR,RESULT):
            self.assertNotIn(s,page)
        with self.assertRaises(ValueError):
            render_catalog(c,tulupov_span_evidence=(RESULT,w.RESULT_SHA,SOURCE,"/missing"))

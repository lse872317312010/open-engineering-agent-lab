"""Wan opt-in source-positive panel with independent frontier scopes."""
import copy
import os
import re
import unittest
from unittest.mock import patch

from oeal.paper_experiments import catalog
from tools.workbench import paper_wan_step_evidence as w
from tools.workbench.paper_experiments import render_catalog

PDF=os.getenv("OEAL_WAN_STEP_PDF")
RESULT=os.getenv("OEAL_WAN_STEP_RESULT")
INDEX=r'<section class="panel" aria-label="前沿按论文核验范围"[^>]*>.*?</section>'


class WanPanel(unittest.TestCase):
    def test_default_and_invalid(self):
        c=catalog()
        with patch.object(w,"load_wan_step_projection",side_effect=AssertionError("no IO")):
            page=render_catalog(c,include_historical=True,frontier_evidence_index=True)
        self.assertEqual(re.sub(INDEX,"",page),render_catalog(c,include_historical=True))
        self.assertEqual(page.count('data-frontier-unknown="1"'),546)
        for opt in (("a",),("a","b","c"),("a",w.RESULT_SHA,"")):
            with self.assertRaises(ValueError):
                render_catalog(c,wan_step_evidence=opt)
        forged=copy.deepcopy(c)
        next(r for r in forged["entries"] if r["doi"]==w.DOI)["gates"]["native"]="pass"
        with self.assertRaises(ValueError):
            render_catalog(forged,wan_step_evidence=("a",w.RESULT_SHA,"b"))

    @unittest.skipUnless(PDF and RESULT,"exact reviewed source and result")
    def test_actual_scope(self):
        c=catalog()
        opts=dict(wan_step_evidence=(RESULT,w.RESULT_SHA,PDF),include_historical=True)
        with patch("benchmarks.wan_fig8_step.replay",side_effect=AssertionError("no replay")):
            noindex=render_catalog(c,**opts)
            page=render_catalog(c,frontier_evidence_index=True,**opts)
        self.assertEqual(re.sub(INDEX,"",page),noindex)
        self.assertEqual(page.count('data-historical-gate="'),240)
        self.assertEqual(page.count('data-frontier-index-doi="'),91)
        self.assertEqual(page.count('data-frontier-unknown="1"'),542)
        self.assertEqual(page.count('data-frontier-scoped="1"'),4)
        token='<section class="local-paper-evidence" data-local-evidence="wan-fig8-step">'
        a=noindex.index(token)
        b=noindex.index("</section>",a)+len("</section>")
        baseline=render_catalog(c,include_historical=True)
        history=r'<[^>]*data-historical-gate="[^"]+"[^>]*>.*?</[^>]+>'
        self.assertEqual(re.findall(history,noindex),re.findall(history,baseline))
        self.assertNotIn(token,noindex[:a]+noindex[b:])
        self.assertIn("54/54",noindex[a:b])
        self.assertIn("未加电流限幅",noindex[a:b])
        row=re.search(rf'<tr data-frontier-index-doi="{re.escape(w.DOI)}">(.*?)</tr>',page)
        self.assertIsNotNone(row)
        for gate in ("publication","hardware"):
            self.assertIn(f'<td data-frontier-dimension="{gate}"><span data-frontier-unknown="1">',
                          row.group(1))
        self.assertNotIn(RESULT,page)
        self.assertNotIn(PDF,page)
        with self.assertRaises(ValueError):
            render_catalog(c,wan_step_evidence=(RESULT,w.RESULT_SHA,"/missing"))

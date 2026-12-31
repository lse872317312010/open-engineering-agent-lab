"""Opt-in Yu source-bound evidence; old evidence and all gates preserved."""
import copy
import os
import re
import unittest
from unittest.mock import patch

from oeal.paper_experiments import catalog
from tools.workbench import paper_yu_coherent_evidence as w
from tools.workbench.paper_experiments import render_catalog

INDEX = r'<section class="panel" aria-label="前沿按论文核验范围"[^>]*>.*?</section>'
SOURCE = os.getenv("OEAL_YU_COHERENT_PDF")
RESULT = os.getenv("OEAL_YU_COHERENT_RESULT")
OLD = os.getenv("OEAL_YU_LNS_RESULT")


class YuCoherentPanel(unittest.TestCase):
    def test_no_source_or_wrong_inputs(self):
        doc=catalog()
        with patch.object(w,"load_yu_coherent_projection",side_effect=AssertionError("no IO")):
            p=render_catalog(doc,include_historical=True,frontier_evidence_index=True)
        self.assertEqual(p.count('data-frontier-unknown="1"'),546)
        self.assertEqual(re.sub(INDEX,"",p),render_catalog(doc,include_historical=True))
        for opt in (("a",),("a","b","c"),("a",w.RESULT_SHA,"")):
            with self.assertRaises(ValueError):
                render_catalog(doc,yu_coherent_evidence=opt,frontier_evidence_index=True)
        forged=copy.deepcopy(doc)
        next(x for x in forged["entries"] if x["doi"]==w.DOI)["gates"]["native"]="pass"
        with self.assertRaises(ValueError):
            render_catalog(forged,yu_coherent_evidence=("a",w.RESULT_SHA,"b"))

    @unittest.skipUnless(RESULT and SOURCE,"exact source & aggregate required")
    def test_actual_scope(self):
        doc=catalog()
        opts={"yu_coherent_evidence":(RESULT,w.RESULT_SHA,SOURCE)}
        if OLD:
            opts["yu_lns_evidence"]=(OLD,
                "6c2067d935fe7a0466134501018d19b709baf9a1d6480a67b6164d66228b58dc",SOURCE)
        with patch("benchmarks.yu_coherent_thd.replay",side_effect=AssertionError("no replay")):
            before=render_catalog(doc,include_historical=True,**opts)
            page=render_catalog(doc,include_historical=True,frontier_evidence_index=True,**opts)
        self.assertEqual(re.sub(INDEX,"",page),before)
        self.assertEqual(page.count('data-frontier-index-doi="'),91)
        self.assertEqual(page.count('data-historical-gate="'),240)
        self.assertEqual(page.count('data-frontier-scoped="1"'),4)
        self.assertEqual(page.count('data-frontier-unknown="1"'),542)
        self.assertIn('data-local-evidence="yu-coherent-thd"',page)
        if OLD:
            self.assertIn("18,000",page)
        self.assertIn("108000",page)
        self.assertIn("864000",page)
        row=re.search(rf'<tr data-frontier-index-doi="{re.escape(w.DOI)}">(.*?)</tr>',page)
        self.assertIsNotNone(row)
        for gate in ("publication","hardware"):
            self.assertIn(f'<td data-frontier-dimension="{gate}"><span data-frontier-unknown="1">',
                          row.group(1))
        for token in ("反向","12个相干","3.16%",w.RESULT_SHA):
            self.assertIn(token,row.group(1))
        self.assertNotIn(RESULT,page)
        self.assertNotIn(SOURCE,page)
        with self.assertRaises(ValueError):
            render_catalog(doc,yu_coherent_evidence=(RESULT,w.RESULT_SHA,"/missing"))

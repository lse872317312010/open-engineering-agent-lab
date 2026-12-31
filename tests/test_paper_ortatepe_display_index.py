"""Ortatepe read-only source display/conditional native index regression."""
import copy
import os
import re
import unittest
from unittest.mock import patch

from oeal.paper_experiments import catalog
from tools.workbench import paper_ortatepe_display_evidence as w
from tools.workbench.paper_experiments import render_catalog

INDEX = r'<section class="panel" aria-label="前沿按论文核验范围"[^>]*>.*?</section>'
SOURCE=os.getenv("OEAL_ORTATEPE_DISPLAY_PDF")
RESULT=os.getenv("OEAL_ORTATEPE_DISPLAY_RESULT")
OLD=os.getenv("OEAL_ORTATEPE_PRIOR_RESULT")


class OrtatepeDisplayIndex(unittest.TestCase):
    def test_none_and_invalid(self):
        doc=catalog()
        with patch.object(w,"load_ortatepe_display_projection",side_effect=AssertionError("no IO")):
            page=render_catalog(doc,include_historical=True,frontier_evidence_index=True)
        self.assertEqual(page.count('data-frontier-unknown="1"'),546)
        self.assertEqual(re.sub(INDEX,"",page),render_catalog(doc,include_historical=True))
        for opt in (("a",),("a","b","c"),("a",w.RESULT_SHA,"")):
            with self.assertRaises(ValueError):
                render_catalog(doc,ortatepe_display_evidence=opt)
        forged=copy.deepcopy(doc)
        next(x for x in forged["entries"] if x["doi"]==w.DOI)["gates"]["native"]="pass"
        with self.assertRaises(ValueError):
            render_catalog(forged,ortatepe_display_evidence=("a",w.RESULT_SHA,"b"))

    @unittest.skipUnless(SOURCE and RESULT,"exact operator-local source and reviewed aggregate")
    def test_actual_scope(self):
        doc=catalog()
        opts={"ortatepe_display_evidence":(RESULT,w.RESULT_SHA,SOURCE)}
        if OLD:
            opts["ortatepe_srls_evidence"]=(OLD,
                "87b73976344ae803e9c95e45889c9f5ecd5e4f6e3c83d87d70b310f9b7f390a8",SOURCE)
        with patch("benchmarks.ortatepe_resistance_display.replay",
                   side_effect=AssertionError("no replay")):
            before=render_catalog(doc,include_historical=True,**opts)
            page=render_catalog(doc,include_historical=True,frontier_evidence_index=True,**opts)
        self.assertEqual(re.sub(INDEX,"",page),before)
        self.assertEqual(page.count('data-frontier-index-doi="'),91)
        self.assertEqual(page.count('data-historical-gate="'),240)
        self.assertEqual(page.count('data-frontier-scoped="1"'),4)
        self.assertEqual(page.count('data-frontier-unknown="1"'),542)
        self.assertIn('data-local-evidence="ortatepe-display-thermal"',page)
        if OLD:
            self.assertIn("SRLS",page)
            self.assertIn("54",page)
        row=re.search(rf'<tr data-frontier-index-doi="{re.escape(w.DOI)}">(.*?)</tr>',page)
        self.assertIsNotNone(row)
        for gate in ("publication","hardware"):
            self.assertIn(f'<td data-frontier-dimension="{gate}"><span data-frontier-unknown="1">',
                          row.group(1))
        for token in ("330min不可见","6配对中心","14400","57600","源温度",w.RESULT_SHA):
            self.assertIn(token,row.group(1))
        self.assertNotIn(RESULT,page)
        self.assertNotIn(SOURCE,page)
        with self.assertRaises(ValueError):
            render_catalog(doc,ortatepe_display_evidence=(RESULT,w.RESULT_SHA,"/missing"))

"""Chen source/diagnostic-only index projection, no new model/native/hardware gates."""
import copy
import os
import re
import unittest
from unittest.mock import patch

from oeal.paper_experiments import catalog
from tools.workbench import paper_chen_dclink_display_evidence as w
from tools.workbench.paper_experiments import render_catalog

INDEX = r'<section class="panel" aria-label="前沿按论文核验范围"[^>]*>.*?</section>'
SOURCE=os.getenv("OEAL_CHEN_DISPLAY_PDF")
RESULT=os.getenv("OEAL_CHEN_DISPLAY_RESULT")
OLD=os.getenv("OEAL_CHEN_DCLINK_PRIOR_ROOT")


class ChenDisplayIndex(unittest.TestCase):
    def test_none_and_invalid(self):
        doc=catalog()
        with patch.object(w,"load_chen_display_projection",side_effect=AssertionError("no IO")):
            page=render_catalog(doc,include_historical=True,frontier_evidence_index=True)
        self.assertEqual(page.count('data-frontier-unknown="1"'),546)
        self.assertEqual(re.sub(INDEX,"",page),render_catalog(doc,include_historical=True))
        for opt in (("a",),("a","b","c"),("a",w.RESULT_SHA,"")):
            with self.assertRaises(ValueError):
                render_catalog(doc,chen_display_evidence=opt)
        forged=copy.deepcopy(doc)
        next(x for x in forged["entries"] if x["doi"]==w.DOI)["gates"]["native"]="pass"
        with self.assertRaises(ValueError):
            render_catalog(forged,chen_display_evidence=("a",w.RESULT_SHA,"b"))

    @unittest.skipUnless(SOURCE and RESULT,"exact operator-local source and reviewed aggregate")
    def test_actual_scope(self):
        doc=catalog()
        opts={"chen_display_evidence":(RESULT,w.RESULT_SHA,SOURCE)}
        if OLD:
            opts["chen_dclink_evidence"]=OLD
        with patch("benchmarks.chen_dclink_display.replay",side_effect=AssertionError("no replay")):
            before=render_catalog(doc,include_historical=True,**opts)
            page=render_catalog(doc,include_historical=True,frontier_evidence_index=True,**opts)
        self.assertEqual(re.sub(INDEX,"",page),before)
        self.assertEqual(page.count('data-frontier-index-doi="'),91)
        self.assertEqual(page.count('data-historical-gate="'),240)
        self.assertEqual(page.count('data-frontier-scoped="1"'),2)
        self.assertEqual(page.count('data-frontier-unknown="1"'),544)
        self.assertIn('data-local-evidence="chen-dclink-display"',page)
        if OLD:
            self.assertIn('id="local-chen-dclink-deadtime"',page)
        row=re.search(rf'<tr data-frontier-index-doi="{re.escape(w.DOI)}">(.*?)</tr>',page)
        self.assertIsNotNone(row)
        for gate in ("algorithm","native","publication","hardware"):
            self.assertIn(f'<td data-frontier-dimension="{gate}"><span data-frontier-unknown="1">',
                          row.group(1))
        for token in ("9/11","2.33%非2.04%","实际分母",w.RESULT_SHA):
            self.assertIn(token,row.group(1))
        self.assertNotIn(RESULT,page)
        self.assertNotIn(SOURCE,page)
        with self.assertRaises(ValueError):
            render_catalog(doc,chen_display_evidence=(RESULT,w.RESULT_SHA,"/missing"))

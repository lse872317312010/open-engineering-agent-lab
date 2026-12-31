"""Sorrentino measured-data index; no manufactured native/publication/hardware gates."""
import copy
import os
import re
import unittest
from unittest.mock import patch

from oeal.paper_experiments import catalog
from tools.workbench import paper_sorrentino_reversal_evidence as w
from tools.workbench.paper_experiments import render_catalog

INDEX = r'<section class="panel" aria-label="前沿按论文核验范围"[^>]*>.*?</section>'
SOURCE = os.getenv("OEAL_SORRENTINO_REVERSAL_SOURCE")
RESULT = os.getenv("OEAL_SORRENTINO_REVERSAL_RESULT")
OLD = os.getenv("OEAL_SORRENTINO_PRIOR_RESULT")


class SorrentinoReversalPanel(unittest.TestCase):
    def test_no_source_and_wrong_inputs(self):
        doc=catalog()
        with patch.object(w,"load_sorrentino_reversal_projection",
                          side_effect=AssertionError("no IO")):
            page=render_catalog(doc,include_historical=True,frontier_evidence_index=True)
        self.assertEqual(page.count('data-frontier-unknown="1"'),546)
        self.assertEqual(re.sub(INDEX,"",page),render_catalog(doc,include_historical=True))
        for opts in (("a",),("a","b","c"),("a",w.RESULT_SHA,"")):
            with self.assertRaises(ValueError):
                render_catalog(doc,sorrentino_reversal_evidence=opts)
        forged=copy.deepcopy(doc)
        next(x for x in forged["entries"] if x["doi"]==w.DOI)["gates"]["native"]="pass"
        with self.assertRaises(ValueError):
            render_catalog(forged,sorrentino_reversal_evidence=("a",w.RESULT_SHA,"b"))

    @unittest.skipUnless(RESULT and SOURCE,"exact local source & reviewed result required")
    def test_actual_scope(self):
        doc=catalog()
        opts={"sorrentino_reversal_evidence":(RESULT,w.RESULT_SHA,SOURCE)}
        if OLD:
            opts["sorrentino_evidence"]=(OLD,
                "97f98f8c6cf54fbe23b4eee3c00cc0e26c9a254b716a520c035764d0e4a1df5d",SOURCE)
        with patch("benchmarks.sorrentino_reversal_scope.replay",
                   side_effect=AssertionError("no replay")):
            before=render_catalog(doc,include_historical=True,**opts)
            page=render_catalog(doc,include_historical=True,frontier_evidence_index=True,**opts)
        self.assertEqual(re.sub(INDEX,"",page),before)
        self.assertEqual(page.count('data-frontier-index-doi="'),91)
        self.assertEqual(page.count('data-historical-gate="'),240)
        self.assertEqual(page.count('data-frontier-scoped="1"'),3)
        self.assertEqual(page.count('data-frontier-unknown="1"'),543)
        self.assertIn('data-local-evidence="sorrentino-reversal"',page)
        if OLD:
            self.assertIn("120,629",page)
        row=re.search(rf'<tr data-frontier-index-doi="{re.escape(w.DOI)}">(.*?)</tr>',page)
        self.assertIsNotNone(row)
        for gate in ("native","publication","hardware"):
            self.assertIn(f'<td data-frontier-dimension="{gate}"><span data-frontier-unknown="1">',
                          row.group(1))
        for token in ("2410/7692","0合法配对","非摩擦真值",w.RESULT_SHA):
            self.assertIn(token,row.group(1))
        self.assertNotIn(RESULT,page)
        self.assertNotIn(SOURCE,page)
        with self.assertRaises(ValueError):
            render_catalog(doc,sorrentino_reversal_evidence=(RESULT,w.RESULT_SHA,"/missing"))

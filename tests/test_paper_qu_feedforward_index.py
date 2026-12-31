"""Qu conditional native aggregate, not author original or hardware acceptance."""
import copy
import os
import re
import unittest
from unittest.mock import patch

from oeal.paper_experiments import catalog
from tools.workbench import paper_qu_feedforward_evidence as witness
from tools.workbench.paper_experiments import render_catalog

INDEX = r'<section class="panel" aria-label="前沿按论文核验范围"[^>]*>.*?</section>'
SOURCE = os.getenv("OEAL_QU_INDEX_PDF")
RESULT = os.getenv("OEAL_QU_INDEX_RESULT")


class QuFeedforwardIndex(unittest.TestCase):
    def test_no_source_and_invalid(self):
        doc = catalog()
        with patch.object(witness, "load_qu_feedforward_projection",
                          side_effect=AssertionError("no source IO")):
            page = render_catalog(doc, include_historical=True, frontier_evidence_index=True)
        self.assertEqual(page.count('data-frontier-unknown="1"'), 546)
        self.assertEqual(re.sub(INDEX, "", page), render_catalog(doc, include_historical=True))
        forged = copy.deepcopy(doc)
        next(r for r in forged["entries"] if r["doi"] == witness.DOI)["gates"]["native"] = "pass"
        opts = {"frontier_evidence_index": True}
        with self.assertRaisesRegex(ValueError, "differs"):
            render_catalog(forged, qu_feedforward_evidence=("a", "b", "c"), **opts)
        with self.assertRaises(ValueError):
            render_catalog(doc, qu_feedforward_evidence=("a",), **opts)
        with self.assertRaisesRegex(ValueError, "reviewed"):
            render_catalog(doc, qu_feedforward_evidence=("a", "0" * 64, "c"), **opts)

    @unittest.skipUnless(SOURCE and RESULT, "exact source and aggregate required")
    def test_actual_scope(self):
        doc = catalog()
        opts = {"qu_feedforward_evidence": (RESULT, witness.RESULT_SHA, SOURCE)}
        before = render_catalog(doc, include_historical=True, **opts)
        page = render_catalog(doc, include_historical=True, frontier_evidence_index=True, **opts)
        self.assertEqual(re.sub(INDEX, "", page), before)
        self.assertEqual(page.count('data-frontier-index-doi="'), 91)
        self.assertEqual(page.count('data-historical-gate="'), 240)
        self.assertEqual(page.count('data-frontier-scoped="1"'), 4)
        self.assertEqual(page.count('data-frontier-unknown="1"'), 542)
        row = re.search(rf'<tr data-frontier-index-doi="{re.escape(witness.DOI)}">(.*?)</tr>', page)
        self.assertIsNotNone(row)
        for gate in ("publication", "hardware"):
            self.assertIn(f'<td data-frontier-dimension="{gate}"><span data-frontier-unknown="1">',
                          row.group(1))
        for token in ("448000", "4 个电机坐标", "0.006060171", "有效1", "84.4%",
                      "未重跑或直接核验原生逐拍记录与账本", witness.RESULT_SHA):
            self.assertIn(token, row.group(1))
        self.assertNotIn(RESULT, page)
        self.assertNotIn(SOURCE, page)
        with self.assertRaises(ValueError):
            render_catalog(doc, frontier_evidence_index=True,
                           qu_feedforward_evidence=(RESULT, witness.RESULT_SHA, "/missing"))

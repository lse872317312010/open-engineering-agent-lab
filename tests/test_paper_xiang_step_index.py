"""Verified finite initial-segment aggregate, not full author closed-loop proof."""

import copy
import os
import re
import unittest
from unittest.mock import patch

from oeal.paper_experiments import catalog
from tools.workbench import paper_xiang_step_evidence as witness
from tools.workbench.paper_experiments import render_catalog

INDEX = r'<section class="panel" aria-label="前沿按论文核验范围"[^>]*>.*?</section>'
SOURCE = os.getenv("OEAL_XIANG_INDEX_PDF")
RESULT = os.getenv("OEAL_XIANG_INDEX_RESULT")


class XiangStepIndex(unittest.TestCase):
    def test_no_source_and_invalid(self):
        doc = catalog()
        with patch.object(witness, "load_xiang_step_projection",
                          side_effect=AssertionError("no source IO")):
            page = render_catalog(doc, include_historical=True, frontier_evidence_index=True)
        self.assertEqual(page.count('data-frontier-unknown="1"'), 546)
        self.assertEqual(re.sub(INDEX, "", page), render_catalog(doc, include_historical=True))
        forged = copy.deepcopy(doc)
        next(r for r in forged["entries"] if r["doi"] == witness.DOI)["gates"]["native"] = "pass"
        opts = {"frontier_evidence_index": True}
        with self.assertRaisesRegex(ValueError, "differs"):
            render_catalog(forged, xiang_step_evidence=("a", "b", "c"), **opts)
        with self.assertRaises(ValueError):
            render_catalog(doc, xiang_step_evidence=("a",), **opts)
        with self.assertRaisesRegex(ValueError, "reviewed"):
            render_catalog(doc, xiang_step_evidence=("a", "0" * 64, "c"), **opts)

    @unittest.skipUnless(SOURCE and RESULT, "exact existing source and aggregate required")
    def test_actual_scope(self):
        doc = catalog()
        opts = {"xiang_step_evidence": (RESULT, witness.RESULT_SHA, SOURCE)}
        with (
            patch("benchmarks.xiang_dual_encoder_step.source_vectors",
                  side_effect=AssertionError("no vector read")),
            patch("benchmarks.xiang_dual_encoder_step.run",
                  side_effect=AssertionError("no replay")),
        ):
            before = render_catalog(doc, include_historical=True, **opts)
            page = render_catalog(
                doc, include_historical=True, frontier_evidence_index=True, **opts
            )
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
        for token in ("375000", "50ms", "不等于3s原生", "33连续不稳定", "6/24", "100µs",
                      "未重跑或直接核验原生逐拍记录与账本", witness.RESULT_SHA):
            self.assertIn(token, row.group(1))
        self.assertNotIn(RESULT, page)
        self.assertNotIn(SOURCE, page)
        with self.assertRaises(ValueError):
            render_catalog(doc, frontier_evidence_index=True,
                           xiang_step_evidence=(RESULT, witness.RESULT_SHA, "/missing"))

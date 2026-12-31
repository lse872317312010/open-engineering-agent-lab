"""Verified finite-angle historical source witness, not author hardware or PLL proof."""

import copy
import os
import re
import unittest
from unittest.mock import patch

from oeal.paper_experiments import catalog
from tools.workbench import paper_kim_fig21_evidence as witness
from tools.workbench.paper_experiments import render_catalog

INDEX = r'<section class="panel" aria-label="前沿按论文核验范围"[^>]*>.*?</section>'
SOURCE = os.getenv("OEAL_KIM_INDEX_PDF")
RESULT = os.getenv("OEAL_KIM_INDEX_RESULT")


class KimFig21Index(unittest.TestCase):
    def test_no_source_and_invalid(self):
        doc = catalog()
        with patch.object(witness, "load_kim_fig21_projection",
                          side_effect=AssertionError("no source IO")):
            page = render_catalog(doc, include_historical=True, frontier_evidence_index=True)
        self.assertEqual(page.count('data-frontier-unknown="1"'), 546)
        self.assertEqual(re.sub(INDEX, "", page), render_catalog(doc, include_historical=True))
        forged = copy.deepcopy(doc)
        next(r for r in forged["entries"] if r["doi"] == witness.DOI)["gates"]["native"] = "pass"
        opts = {"frontier_evidence_index": True}
        with self.assertRaisesRegex(ValueError, "differs"):
            render_catalog(forged, kim_fig21_evidence=("a", "b", "c"), **opts)
        with self.assertRaises(ValueError):
            render_catalog(doc, kim_fig21_evidence=("a",), **opts)
        with self.assertRaisesRegex(ValueError, "reviewed"):
            render_catalog(doc, kim_fig21_evidence=("a", "0" * 64, "c"), **opts)

    @unittest.skipUnless(SOURCE and RESULT, "exact VOR and reviewed aggregate required")
    def test_actual_scope(self):
        doc = catalog()
        opts = {"kim_fig21_evidence": (RESULT, witness.RESULT_SHA, SOURCE)}
        with (
            patch("benchmarks.kim_fig21_angle.replay", side_effect=AssertionError("no replay")),
            patch("benchmarks.kim_fig21_angle.carrier", side_effect=AssertionError("no native")),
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
        for token in ("384", "6528", "59976", "408 周期", "非实测RMS过载",
                      "未复现原文∓0.8", "未重跑或直接核验原生逐拍记录与账本", witness.RESULT_SHA):
            self.assertIn(token, row.group(1))
        self.assertNotIn(RESULT, page)
        self.assertNotIn(SOURCE, page)
        with self.assertRaises(ValueError):
            render_catalog(doc, frontier_evidence_index=True,
                           kim_fig21_evidence=(RESULT, witness.RESULT_SHA, "/missing"))

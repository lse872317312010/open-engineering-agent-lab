"""Verified source and static diagnostics only; four formal gates remain unknown."""

import copy
import os
import re
import unittest
from unittest.mock import patch

from oeal.paper_experiments import catalog
from tools.workbench import paper_skarolek_fig1112_evidence as witness
from tools.workbench.paper_experiments import render_catalog

INDEX = r'<section class="panel" aria-label="前沿按论文核验范围"[^>]*>.*?</section>'
SOURCE = os.getenv("OEAL_SKAROLEK_INDEX_PDF")
RESULT = os.getenv("OEAL_SKAROLEK_INDEX_RESULT")


class SkarolekFig1112Index(unittest.TestCase):
    def test_no_source_and_invalid(self):
        doc = catalog()
        with patch.object(witness, "load_skarolek_fig1112_projection",
                          side_effect=AssertionError("no source IO")):
            page = render_catalog(doc, include_historical=True, frontier_evidence_index=True)
        self.assertEqual(page.count('data-frontier-unknown="1"'), 546)
        self.assertEqual(re.sub(INDEX, "", page), render_catalog(doc, include_historical=True))
        forged = copy.deepcopy(doc)
        next(r for r in forged["entries"] if r["doi"] == witness.DOI)["gates"]["native"] = "pass"
        opts = {"frontier_evidence_index": True}
        with self.assertRaisesRegex(ValueError, "differs"):
            render_catalog(forged, skarolek_fig1112_evidence=("a", "b", "c"), **opts)
        with self.assertRaises(ValueError):
            render_catalog(doc, skarolek_fig1112_evidence=("a",), **opts)
        with self.assertRaisesRegex(ValueError, "reviewed"):
            render_catalog(doc, skarolek_fig1112_evidence=("a", "0" * 64, "c"), **opts)

    @unittest.skipUnless(SOURCE and RESULT, "exact existing VOR and aggregate required")
    def test_actual_scope(self):
        doc = catalog()
        opts = {"skarolek_fig1112_evidence": (RESULT, witness.RESULT_SHA, SOURCE)}
        with (
            patch("benchmarks.skarolek_fig1112_input.source",
                  side_effect=AssertionError("no figure decode")),
            patch("benchmarks.skarolek_fig1112_input.run",
                  side_effect=AssertionError("no replay")),
        ):
            before = render_catalog(doc, include_historical=True, **opts)
            page = render_catalog(
                doc, include_historical=True, frontier_evidence_index=True, **opts
            )
        self.assertEqual(re.sub(INDEX, "", page), before)
        self.assertEqual(page.count('data-frontier-index-doi="'), 91)
        self.assertEqual(page.count('data-historical-gate="'), 240)
        self.assertEqual(page.count('data-frontier-scoped="1"'), 2)
        self.assertEqual(page.count('data-frontier-unknown="1"'), 544)
        row = re.search(rf'<tr data-frontier-index-doi="{re.escape(witness.DOI)}">(.*?)</tr>', page)
        self.assertIsNotNone(row)
        for gate in ("algorithm", "native", "publication", "hardware"):
            self.assertIn(f'<td data-frontier-dimension="{gate}"><span data-frontier-unknown="1">',
                          row.group(1))
        for token in ("315", "284/300", "224/284", "[1,1]", "4 个静态导数", "6 个电压圆拒绝",
                      "并不证明严格单调", "不是完整算法或原生动态仿真", witness.RESULT_SHA):
            self.assertIn(token, row.group(1))
        self.assertNotIn(RESULT, page)
        self.assertNotIn(SOURCE, page)
        with self.assertRaises(ValueError):
            render_catalog(doc, frontier_evidence_index=True,
                           skarolek_fig1112_evidence=(RESULT, witness.RESULT_SHA, "/missing"))

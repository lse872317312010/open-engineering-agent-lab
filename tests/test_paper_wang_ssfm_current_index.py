"""Only verified source and static diagnostic Wang Fig4 scope; four gates unknown."""

import copy
import os
import re
import unittest
from unittest.mock import patch

from oeal.paper_experiments import catalog
from tools.workbench import paper_wang_ssfm_current_evidence as witness
from tools.workbench.paper_experiments import render_catalog

INDEX = r'<section class="panel" aria-label="前沿按论文核验范围"[^>]*>.*?</section>'
SOURCE = os.getenv("OEAL_WANG_CURRENT_INDEX_PDF")
RESULT = os.getenv("OEAL_WANG_CURRENT_INDEX_RESULT")
PRIOR = os.getenv("OEAL_WANG_CURRENT_INDEX_PRIOR")


class WangCurrentIndex(unittest.TestCase):
    def test_no_source_and_invalid(self):
        doc = catalog()
        with patch.object(witness, "load_wang_ssfm_current_projection",
                          side_effect=AssertionError("no source IO")):
            page = render_catalog(doc, include_historical=True, frontier_evidence_index=True)
        self.assertEqual(page.count('data-frontier-unknown="1"'), 546)
        self.assertEqual(re.sub(INDEX, "", page), render_catalog(doc, include_historical=True))
        forged = copy.deepcopy(doc)
        next(r for r in forged["entries"] if r["doi"] == witness.DOI)["gates"]["native"] = "pass"
        opts = {"frontier_evidence_index": True}
        with self.assertRaisesRegex(ValueError, "differs"):
            render_catalog(forged, wang_ssfm_current_evidence=("a", "b", "c", "d"), **opts)
        with self.assertRaises(ValueError):
            render_catalog(doc, wang_ssfm_current_evidence=("a",), **opts)
        with self.assertRaisesRegex(ValueError, "reviewed"):
            render_catalog(doc, wang_ssfm_current_evidence=("a", "0" * 64, "c", "d"), **opts)

    @unittest.skipUnless(SOURCE and RESULT and PRIOR, "exact source and both aggregates required")
    def test_actual_scope(self):
        doc = catalog()
        opts = {"wang_ssfm_current_evidence": (RESULT, witness.RESULT_SHA, SOURCE, PRIOR)}
        with (
            patch("benchmarks.wang_ssfm_current_consistency.display",
                  side_effect=AssertionError("no source image")),
            patch("benchmarks.wang_ssfm_current_consistency.run",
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
        for token in ("1.439101", "1.007278", "1.291446", "152 个", ".3直接值缺失",
                      "无积分或动态仿真", "CC BY-ND", witness.RESULT_SHA, witness.OLD_SHA):
            self.assertIn(token, row.group(1))
        for path in (SOURCE, RESULT, PRIOR):
            self.assertNotIn(path, page)
        with self.assertRaises(ValueError):
            render_catalog(doc, frontier_evidence_index=True,
                           wang_ssfm_current_evidence=(RESULT, witness.RESULT_SHA, SOURCE,
                                                       "/missing"))

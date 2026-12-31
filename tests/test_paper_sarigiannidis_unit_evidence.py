"""Source-bound opt-in Sarigiannidis display without simulation or image decode."""
import copy
import os
import re
import unittest
from unittest.mock import patch

from oeal.paper_experiments import catalog
from tools.workbench import paper_sarigiannidis_unit_evidence as w
from tools.workbench.paper_experiments import render_catalog

SOURCE = os.getenv("OEAL_SARIGIANNIDIS_DISPLAY_SOURCE")
RESULT = os.getenv("OEAL_SARIGIANNIDIS_DISPLAY_RESULT")
INDEX = r'<section class="panel" aria-label="前沿按论文核验范围"[^>]*>.*?</section>'


class UnitDisplayPanel(unittest.TestCase):
    def test_default_and_invalid(self):
        c = catalog()
        with patch.object(w, "load_sarigiannidis_unit_projection", side_effect=AssertionError):
            page = render_catalog(c, include_historical=True, frontier_evidence_index=True)
        self.assertEqual(re.sub(INDEX, "", page), render_catalog(c, include_historical=True))
        self.assertEqual(page.count('data-frontier-unknown="1"'), 546)
        for opt in (("a",), ("a", "b", "c"), ("a", w.RESULT_SHA, "")):
            with self.assertRaises(ValueError):
                render_catalog(c, sarigiannidis_unit_evidence=opt)
        forged = copy.deepcopy(c)
        next(r for r in forged["entries"] if r["doi"] == w.DOI)["gates"]["native"] = "pass"
        with self.assertRaises(ValueError):
            render_catalog(forged, sarigiannidis_unit_evidence=("a", w.RESULT_SHA, "b"))

    @unittest.skipUnless(SOURCE and RESULT, "exact reviewed source and result")
    def test_actual_scope(self):
        c = catalog()
        opts = dict(sarigiannidis_unit_evidence=(RESULT, w.RESULT_SHA, SOURCE),
                    include_historical=True)
        with patch("benchmarks.sarigiannidis_unit_display.replay", side_effect=AssertionError), \
             patch("benchmarks.sarigiannidis_unit_display.scan", side_effect=AssertionError):
            noindex = render_catalog(c, **opts)
            page = render_catalog(c, frontier_evidence_index=True, **opts)
        self.assertEqual(re.sub(INDEX, "", page), noindex)
        self.assertEqual(page.count('data-historical-gate="'), 240)
        self.assertEqual(page.count('data-frontier-index-doi="'), 91)
        self.assertEqual(page.count('data-frontier-unknown="1"'), 544)
        self.assertEqual(page.count('data-frontier-scoped="1"'), 2)
        self.assertIn("两张仿真图绝非同步配对", page)
        self.assertIn("窄5/6", page)
        self.assertIn("非已证实硬上限", page)
        row = re.search(rf'<tr data-frontier-index-doi="{re.escape(w.DOI)}">(.*?)</tr>', page)
        self.assertIsNotNone(row)
        for gate in ("algorithm", "native", "publication", "hardware"):
            self.assertIn(f'<td data-frontier-dimension="{gate}"><span data-frontier-unknown="1">',
                          row.group(1))
        self.assertNotIn(RESULT, page)
        self.assertNotIn(SOURCE, page)
        with self.assertRaises(ValueError):
            render_catalog(c, sarigiannidis_unit_evidence=(RESULT, w.RESULT_SHA, "/missing"))

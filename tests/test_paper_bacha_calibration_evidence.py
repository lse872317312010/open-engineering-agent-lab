"""Source-positive record calibration panel without fit or author code."""
import copy
import os
import re
import unittest
from unittest.mock import patch

from oeal.paper_experiments import catalog
from tools.workbench import paper_bacha_calibration_evidence as w
from tools.workbench.paper_experiments import render_catalog

SOURCE = os.getenv("OEAL_BACHA_CALIBRATION_ARCHIVE")
RESULT = os.getenv("OEAL_BACHA_CALIBRATION_RESULT")
INDEX = r'<section class="panel" aria-label="前沿按论文核验范围"[^>]*>.*?</section>'


class BachaCalibrationPanel(unittest.TestCase):
    def test_default_and_invalid(self):
        c = catalog()
        with patch.object(w, "load_bacha_calibration_projection", side_effect=AssertionError):
            page = render_catalog(c, include_historical=True, frontier_evidence_index=True)
        self.assertEqual(re.sub(INDEX, "", page), render_catalog(c, include_historical=True))
        self.assertEqual(page.count('data-frontier-unknown="1"'), 546)
        for opt in (("a",), ("a", "b", "c"), ("a", w.RESULT_SHA, "")):
            with self.assertRaises(ValueError):
                render_catalog(c, bacha_calibration_evidence=opt)
        forged = copy.deepcopy(c)
        next(r for r in forged["entries"] if r["doi"] == w.DOI)["gates"]["native"] = "pass"
        with self.assertRaises(ValueError):
            render_catalog(forged, bacha_calibration_evidence=("a", w.RESULT_SHA, "b"))

    @unittest.skipUnless(SOURCE and RESULT, "exact reviewed source and result")
    def test_actual_scope(self):
        c = catalog()
        opts = dict(bacha_calibration_evidence=(RESULT, w.RESULT_SHA, SOURCE),
                    include_historical=True)
        with patch("benchmarks.bacha_calibration_groups.assess", side_effect=AssertionError), \
             patch("benchmarks.bacha_calibration_groups.groups", side_effect=AssertionError):
            noindex = render_catalog(c, **opts)
            page = render_catalog(c, frontier_evidence_index=True, **opts)
        self.assertEqual(re.sub(INDEX, "", page), noindex)
        self.assertEqual(page.count('data-historical-gate="'), 240)
        self.assertEqual(page.count('data-frontier-index-doi="'), 91)
        self.assertEqual(page.count('data-frontier-unknown="1"'), 544)
        self.assertEqual(page.count('data-frontier-scoped="1"'), 2)
        self.assertIn("9/9留出类训练未见", page)
        self.assertIn("非已标定物理真温度", page)
        self.assertIn("没有故障标签", page)
        self.assertIn("1k仅是假设反例", page)
        self.assertIn("UTF-16元数据、README及转换代码均为10k", page)
        row = re.search(rf'<tr data-frontier-index-doi="{re.escape(w.DOI)}">(.*?)</tr>', page)
        self.assertIsNotNone(row)
        for gate in ("algorithm", "native", "publication", "hardware"):
            self.assertIn(f'<td data-frontier-dimension="{gate}"><span data-frontier-unknown="1">',
                          row.group(1))
        self.assertNotIn(RESULT, page)
        self.assertNotIn(SOURCE, page)
        with self.assertRaises(ValueError):
            render_catalog(c, bacha_calibration_evidence=(RESULT, w.RESULT_SHA, "/missing"))

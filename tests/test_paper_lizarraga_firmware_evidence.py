"""Private opt-in reviewed Lizarraga panel, without source execution."""
import copy
import os
import re
import unittest
from unittest.mock import patch

from oeal.paper_experiments import catalog
from tools.workbench import paper_lizarraga_firmware_evidence as w
from tools.workbench.paper_experiments import render_catalog

SOURCE = os.getenv("OEAL_LIZARRAGA_FIRMWARE_SOURCE")
RESULT = os.getenv("OEAL_LIZARRAGA_FIRMWARE_RESULT")
INDEX = r'<section class="panel" aria-label="前沿按论文核验范围"[^>]*>.*?</section>'


class LizarragaPanel(unittest.TestCase):
    def test_default_and_invalid(self):
        c = catalog()
        with patch.object(w, "load_lizarraga_firmware_projection", side_effect=AssertionError):
            page = render_catalog(c, include_historical=True, frontier_evidence_index=True)
        self.assertEqual(re.sub(INDEX, "", page), render_catalog(c, include_historical=True))
        self.assertEqual(page.count('data-frontier-unknown="1"'), 546)
        for opt in (("a",), ("a", "b", "c"), ("a", w.RESULT_SHA, "")):
            with self.assertRaises(ValueError):
                render_catalog(c, lizarraga_firmware_evidence=opt)
        forged = copy.deepcopy(c)
        next(r for r in forged["entries"] if r["doi"] == w.DOI)["gates"]["native"] = "pass"
        with self.assertRaises(ValueError):
            render_catalog(forged, lizarraga_firmware_evidence=("a", w.RESULT_SHA, "b"))

    @unittest.skipUnless(SOURCE and RESULT, "exact reviewed source and result")
    def test_actual_scope(self):
        c = catalog()
        opts = dict(lizarraga_firmware_evidence=(RESULT, w.RESULT_SHA, SOURCE),
                    include_historical=True)
        with patch("benchmarks.lizarraga_firmware_replay.replay", side_effect=AssertionError):
            noindex = render_catalog(c, **opts)
            page = render_catalog(c, frontier_evidence_index=True, **opts)
        self.assertEqual(re.sub(INDEX, "", page), noindex)
        self.assertEqual(page.count('data-historical-gate="'), 240)
        self.assertEqual(page.count('data-frontier-index-doi="'), 91)
        self.assertEqual(page.count('data-frontier-unknown="1"'), 543)
        self.assertEqual(page.count('data-frontier-scoped="1"'), 3)
        self.assertIn("无后续保持", page)
        self.assertIn("强制日志标记", page)
        self.assertIn("1kHz/8bit", page)
        self.assertIn("546/367/277", page)
        row = re.search(rf'<tr data-frontier-index-doi="{re.escape(w.DOI)}">(.*?)</tr>', page)
        self.assertIsNotNone(row)
        for gate in ("native", "publication", "hardware"):
            self.assertIn(f'<td data-frontier-dimension="{gate}"><span data-frontier-unknown="1">',
                          row.group(1))
        self.assertNotIn(RESULT, page)
        self.assertNotIn(SOURCE, page)
        with self.assertRaises(ValueError):
            render_catalog(c, lizarraga_firmware_evidence=(RESULT, w.RESULT_SHA, "/missing"))

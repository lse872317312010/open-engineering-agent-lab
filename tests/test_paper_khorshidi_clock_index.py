"""Khorshidi only source/diagnostic typed scope; no actual device clock."""

import os
import re
import unittest
from unittest.mock import patch

from oeal.paper_experiments import catalog
from tools.workbench import paper_khorshidi_clock_evidence as m
from tools.workbench.paper_experiments import render_catalog

INDEX = r'<section class="panel" aria-label="前沿按论文核验范围"[^>]*>.*?</section>'
RESULT=os.getenv("OEAL_KHORSHIDI_CLOCK_JSON")
SOURCE=os.getenv("OEAL_KHORSHIDI_CLOCK_SOURCE")


class ClockIndexTest(unittest.TestCase):
    def test_no_source(self):
        doc=catalog()
        with patch.object(m,"load_khorshidi_clock_projection",side_effect=AssertionError):
            page=render_catalog(doc,include_historical=True,frontier_evidence_index=True)
        self.assertEqual(page.count('data-frontier-unknown="1"'),546)
        self.assertEqual(re.sub(INDEX,"",page),render_catalog(doc,include_historical=True))

    @unittest.skipUnless(RESULT and SOURCE,"exact local source and aggregate required")
    def test_source_and_diagnostic_only(self):
        doc=catalog()
        opts=dict(khorshidi_clock_evidence=(RESULT,m.RESULT_SHA,SOURCE))
        with patch("benchmarks.khorshidi_joint_clock_holdout.run",side_effect=AssertionError):
            before=render_catalog(doc,include_historical=True,**opts)
            page=render_catalog(doc,include_historical=True,frontier_evidence_index=True,**opts)
        self.assertEqual(re.sub(INDEX,"",page),before)
        self.assertEqual(page.count('data-frontier-index-doi="'),91)
        self.assertEqual(page.count('data-historical-gate="'),240)
        self.assertEqual(page.count('data-frontier-scoped="1"'),2)
        self.assertEqual(page.count('data-frontier-unknown="1"'),544)
        row=re.search(rf'<tr data-frontier-index-doi="{re.escape(m.DOI)}">(.*?)</tr>',page)
        self.assertIsNotNone(row)
        for gate in ("algorithm","native","publication","hardware"):
            self.assertIn(f'<td data-frontier-dimension="{gate}"><span data-frontier-unknown="1">',
                          row.group(1))
        for v in ("非IEEE VOR","留出12个中心/梯形比较全变差","非设备时钟",m.RESULT_SHA):
            self.assertIn(v,row.group(1))
        self.assertNotIn(RESULT,page)
        self.assertNotIn(SOURCE,page)

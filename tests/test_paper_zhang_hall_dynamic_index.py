"""Zhang Hall Fig24 opt-in evidence cells, no physical simulation promotion."""
import copy
import os
import re
import unittest
from unittest.mock import patch

from oeal.paper_experiments import catalog
from tools.workbench import paper_zhang_hall_dynamic_evidence as p
from tools.workbench.paper_experiments import render_catalog

INDEX=r'<section class="panel" aria-label="前沿按论文核验范围"[^>]*>.*?</section>'
UNKNOWN="本次未加载相应核验凭证"


def cell(page,doi,dimension):
    r=re.search(rf'<tr data-frontier-index-doi="{re.escape(doi)}">(.*?)</tr>',page)
    if r is None:
        raise AssertionError("missing frontier row")
    c=re.search(rf'<td data-frontier-dimension="{dimension}">(.*?)</td>',r.group(1))
    if c is None:
        raise AssertionError("missing frontier cell")
    return c.group(1)


class ZhangHallDynamicIndex(unittest.TestCase):
    def test_absent_flag_and_rejected_source(self):
        doc=catalog()
        with patch.object(p,"load_zhang_hall_dynamic_projection",side_effect=AssertionError("IO")):
            html=render_catalog(doc,include_historical=True,frontier_evidence_index=True)
        self.assertEqual(html.count('data-frontier-index-doi="'),91)
        self.assertEqual(html.count('data-frontier-unknown="1"'),546)
        self.assertEqual(html.count('data-historical-gate="'),240)
        forged=copy.deepcopy(doc)
        next(a for a in forged["entries"] if a["doi"]==p.DOI)["gates"]["native"]="pass"
        for option in (("missing",),("missing","0"*64,"missing")):
            with self.assertRaises(ValueError):
                render_catalog(doc,frontier_evidence_index=True,zhang_hall_dynamic_evidence=option)
        with self.assertRaisesRegex(ValueError,"differs"):
            render_catalog(forged,frontier_evidence_index=True,
                           zhang_hall_dynamic_evidence=("missing",p.RESULT_SHA,"missing"))

    @unittest.skipUnless(os.getenv("OEAL_ZHANG_HALL_DYNAMIC_RESULT") and
                         os.getenv("OEAL_ZHANG_HALL_DYNAMIC_PDF"),"exact local result/PDF absent")
    def test_actual_scoped_observations(self):
        doc=catalog()
        opt=(os.environ["OEAL_ZHANG_HALL_DYNAMIC_RESULT"],p.RESULT_SHA,
             os.environ["OEAL_ZHANG_HALL_DYNAMIC_PDF"])
        args=dict(include_historical=True,zhang_hall_dynamic_evidence=opt)
        before=render_catalog(doc,**args)
        html=render_catalog(doc,frontier_evidence_index=True,**args)
        self.assertEqual(re.sub(INDEX,"",html),before)
        self.assertEqual(html.count('data-frontier-index-doi="'),91)
        self.assertEqual(html.count('data-historical-gate="'),240)
        self.assertEqual(html.count('data-frontier-scoped="1"'),3)
        self.assertEqual(html.count('data-frontier-unknown="1"'),543)
        for gate in ("native","publication","hardware"):
            self.assertIn(UNKNOWN,cell(html,p.DOI,gate))
        self.assertIn(p.RESULT_SHA,cell(html,p.DOI,"source"))
        self.assertIn("非VOR",cell(html,p.DOI,"source"))
        self.assertIn("10 个已知角度条件",cell(html,p.DOI,"algorithm"))
        self.assertIn("非完整 MCCF/PLL/FOC",cell(html,p.DOI,"algorithm"))
        self.assertIn("1136 个有效时间拟合、284 个零速",cell(html,p.DOI,"diagnostic"))
        self.assertIn("不是物理电机原生仿真",cell(html,p.DOI,"diagnostic"))
        self.assertNotIn(opt[0],html)
        self.assertNotIn(opt[2],html)

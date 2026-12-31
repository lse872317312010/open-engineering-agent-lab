"""Lu private source and static algorithm index; no dynamic gate inference."""
import copy
import os
import re
import unittest
from unittest.mock import patch

from oeal.paper_experiments import catalog
from tools.workbench import paper_lu_display_evidence as w
from tools.workbench.paper_experiments import render_catalog

INDEX = r'<section class="panel" aria-label="前沿按论文核验范围"[^>]*>.*?</section>'
SOURCE=os.getenv("OEAL_LU_DISPLAY_PDF")
RESULT=os.getenv("OEAL_LU_DISPLAY_RESULT")
OLD=os.getenv("OEAL_LU_PRIOR_RESULT")


class LuDisplayIndex(unittest.TestCase):
    def test_none_and_invalid(self):
        doc=catalog()
        with patch.object(w,"load_lu_display_projection",side_effect=AssertionError("no IO")):
            page=render_catalog(doc,include_historical=True,frontier_evidence_index=True)
        self.assertEqual(page.count('data-frontier-unknown="1"'),546)
        self.assertEqual(re.sub(INDEX,"",page),render_catalog(doc,include_historical=True))
        for opt in (("a",),("a","b","c"),("a",w.RESULT_SHA,"")):
            with self.assertRaises(ValueError):
                render_catalog(doc,lu_display_evidence=opt)
        forged=copy.deepcopy(doc)
        next(x for x in forged["entries"] if x["doi"]==w.DOI)["gates"]["native"]="pass"
        with self.assertRaises(ValueError):
            render_catalog(forged,lu_display_evidence=("a",w.RESULT_SHA,"b"))

    @unittest.skipUnless(SOURCE and RESULT,"exact source and reviewed aggregate required")
    def test_actual_scope(self):
        doc=catalog()
        opts={"lu_display_evidence":(RESULT,w.RESULT_SHA,SOURCE)}
        if OLD:
            opts["lu_composite_evidence"]=(OLD,
                "4e938332ee7b3b129f12119425830f41dfa6c3706a50c05dfc69f10541da97cd",SOURCE)
        with patch("benchmarks.lu_display_torque_scope.replay",
                   side_effect=AssertionError("no replay")):
            before=render_catalog(doc,include_historical=True,**opts)
            page=render_catalog(doc,include_historical=True,frontier_evidence_index=True,**opts)
        self.assertEqual(re.sub(INDEX,"",page),before)
        self.assertEqual(page.count('data-frontier-index-doi="'),91)
        self.assertEqual(page.count('data-historical-gate="'),240)
        self.assertEqual(page.count('data-frontier-scoped="1"'),3)
        self.assertEqual(page.count('data-frontier-unknown="1"'),543)
        self.assertIn('data-local-evidence="lu-display-torque"',page)
        if OLD:
            self.assertIn("Lu/Kang/Shen 2026 复合调节器与死拍电流",page)
        row=re.search(rf'<tr data-frontier-index-doi="{re.escape(w.DOI)}">(.*?)</tr>',page)
        self.assertIsNotNone(row)
        for gate in ("native","publication","hardware"):
            self.assertIn(f'<td data-frontier-dimension="{gate}"><span data-frontier-unknown="1">',
                          row.group(1))
        for token in ("峰峰值一半","分图不同步","不证明实际错误",w.RESULT_SHA):
            self.assertIn(token,row.group(1))
        self.assertNotIn(RESULT,page)
        self.assertNotIn(SOURCE,page)
        with self.assertRaises(ValueError):
            render_catalog(doc,lu_display_evidence=(RESULT,w.RESULT_SHA,"/missing"))

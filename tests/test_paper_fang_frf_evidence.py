"""Source-positive fixed24 Fang FRF panel and fail-closed opt-in route."""
import copy
import os
import unittest
from unittest.mock import patch

from oeal.paper_experiments import catalog
from tools.workbench import paper_fang_frf_evidence as w
from tools.workbench.paper_experiments import render_catalog

PDF = os.getenv("OEAL_FANG_FRF_PDF")
RESULT = os.getenv("OEAL_FANG_FRF_RESULT")
FIG13 = os.getenv("OEAL_FANG_FIG13_RESULT")
PLATEAUS = os.getenv("OEAL_FANG_PLATEAUS_RESULT")


class FangFRFPanel(unittest.TestCase):
    def test_default_and_partial(self):
        c = catalog()
        with patch.object(w,"load_fang_frf_projection",side_effect=AssertionError("no IO")):
            page = render_catalog(c,include_historical=True,frontier_evidence_index=True)
        self.assertNotIn('data-local-evidence="fang-table2-frf"',page)
        self.assertEqual(page.count('data-historical-gate="'),240)
        for option in (("a",),("a","b","c"),("a",w.RESULT_SHA,"")):
            with self.assertRaises(ValueError):
                render_catalog(c,include_historical=True,fang_frf_evidence=option)
        forged=copy.deepcopy(c)
        next(r for r in forged["entries"] if r["doi"]==w.DOI)["gates"]["native"]="pass"
        with self.assertRaises(ValueError):
            render_catalog(forged,include_historical=True,fang_frf_evidence=("a",w.RESULT_SHA,"b"))

    @unittest.skipUnless(PDF and RESULT,"exact operator-local Fang result and PDF")
    def test_actual_historical_scope(self):
        c=catalog()
        args=dict(include_historical=True,frontier_evidence_index=True)
        if FIG13:
            args["fang_fig13_evidence"]=(FIG13,
                "05a06e056dc572d152575d7a0c6d89dc8af94d3d57fd0333f89e28165cbb37cc",PDF)
        if PLATEAUS:
            args["fang_source_plateaus_evidence"]=(PLATEAUS,
                "638ac264bc86938dea0aa07068bd913f13b38ddcf073d1eed447799544ff6d44",PDF)
        before=render_catalog(c,**args)
        with patch("benchmarks.fang_table2_frf.replay",side_effect=AssertionError("no replay")):
            page=render_catalog(c,fang_frf_evidence=(RESULT,w.RESULT_SHA,PDF),**args)
        token='<section class="local-paper-evidence" data-local-evidence="fang-table2-frf">'
        start=page.index(token)
        end=page.index("</section>",start)+len("</section>")
        self.assertEqual(page[:start]+page[end:],before)
        self.assertIn("0/18",page[start:end])
        self.assertIn("102",page[start:end])
        self.assertEqual(page.count('data-historical-gate="'),240)
        self.assertEqual(page.count('data-frontier-unknown="1"'),546)
        self.assertNotIn(RESULT,page)
        self.assertNotIn(PDF,page)
        with self.assertRaises(ValueError):
            render_catalog(c,fang_frf_evidence=(RESULT,w.RESULT_SHA,"/missing"),**args)

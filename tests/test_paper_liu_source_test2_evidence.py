"""Exact source-positive Liu Test2 opt-in fixed24 panel and fail-closed route."""
import copy
import os
import unittest
from unittest.mock import patch

from oeal.paper_experiments import catalog
from tools.workbench import paper_liu_source_test2_evidence as w
from tools.workbench.paper_experiments import render_catalog

PDF = os.getenv("OEAL_LIU_TEST2_PDF")
FILES = [os.getenv("OEAL_LIU_TEST2_"+k.upper()) for k in w.RESULTS]
PRIOR = os.getenv("OEAL_LIU_TEST2_DISPLAY")
RECEIPT = os.getenv("OEAL_LIU_TEST2_DISPLAY_RECEIPT")
TEST1 = os.getenv("OEAL_LIU_TEST2_TEST1_ROOT")


class LiuTest2Panel(unittest.TestCase):
    def test_default_and_partial(self):
        c = catalog()
        with patch.object(w,"load_liu_source_test2_projection",side_effect=AssertionError("no IO")):
            page = render_catalog(c,include_historical=True,frontier_evidence_index=True)
        self.assertNotIn('data-local-evidence="liu-source-test2"',page)
        self.assertEqual(page.count('data-historical-gate="'),240)
        for option in (("a",),tuple("a" for _ in range(9))):
            with self.assertRaises(ValueError):
                render_catalog(c,include_historical=True,liu_cta_test2_evidence=option)
        forged=copy.deepcopy(c)
        next(r for r in forged["entries"] if r["doi"]==w.DOI)["gates"]["native"]="pass"
        with self.assertRaises(ValueError):
            render_catalog(forged,include_historical=True,liu_cta_test2_evidence=tuple("a"*9))

    @unittest.skipUnless(PDF and all(FILES) and PRIOR and RECEIPT,"exact local reviewed inputs")
    def test_actual_historical_scope(self):
        c=catalog()
        args=dict(include_historical=True,frontier_evidence_index=True,
                  liu_cta_test234_evidence=(PRIOR,RECEIPT,PDF,w.DISPLAY_SHA))
        if TEST1:
            args["liu_cta_evidence"]=(TEST1,
                "d7df90f4794c900c5c02b26ab8d6c9aa3c76bf5ca53023c2a4e6502722439d6b")
        opts=[]
        for path,(digest,_size) in zip(FILES,w.RESULTS.values(),strict=True):
            opts.extend((path,digest))
        opts.extend((PDF,PRIOR,RECEIPT))
        before=render_catalog(c,**args)
        with patch("benchmarks.liu_source_test2.run",side_effect=AssertionError("no replay")):
            page=render_catalog(c,liu_cta_test2_evidence=opts,**args)
        tag='<section class="local-paper-evidence" data-local-evidence="liu-source-test2">'
        start=page.index(tag)
        end=page.index("</section>",start)+len("</section>")
        self.assertEqual(page[:start]+page[end:],before)
        for word in ("600万","0/3","2/3","5.952227","138","10kHz PWM"):
            self.assertIn(word,page[start:end])
        self.assertEqual(page.count('data-historical-gate="'),240)
        self.assertEqual(page.count('data-frontier-unknown="1"'),546)
        for path in (PDF,PRIOR,RECEIPT,*FILES):
            self.assertNotIn(path,page[start:end])
        for position,new in ((0,FILES[1]),(1,"0"*64),(6,"/missing"),(7,"/missing"),(8,"/missing")):
            wrong=opts.copy()
            wrong[position]=new
            with self.assertRaises(ValueError):
                render_catalog(c,liu_cta_test2_evidence=wrong,**args)

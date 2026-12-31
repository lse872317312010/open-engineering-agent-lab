import copy
import os
import re
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from benchmarks.paper_inventory import inventory
from oeal.paper_experiments import catalog, load_manifest
from tools.workbench import paper_liu_test2_pwm_epoch_evidence as w
from tools.workbench.paper_experiments import render_catalog

PDF=os.getenv("OEAL_LIU_TEST2_PDF")
RESULT=os.getenv("OEAL_LIU_PWM_EPOCH_RESULT")


class LiuPwmPanel(unittest.TestCase):
    def test_default_and_wrong(self):
        c=catalog()
        with patch.object(w,"load_liu_pwm_epoch_projection",side_effect=AssertionError):
            page=render_catalog(c,include_historical=True)
        self.assertNotIn('data-local-evidence="liu-test2-pwm-epoch"',page)
        for opt in (("x",),("a","b",""),("a","b","c","d")):
            with self.assertRaises(ValueError):
                render_catalog(c,include_historical=True,liu_pwm_epoch_evidence=opt)
        with self.assertRaises(ValueError):
            render_catalog(c,liu_pwm_epoch_evidence=("a","b","c"))
        row=next(x for x in c["entries"] if x["doi"]==w.DOI)
        raw=next(x for x in load_manifest()["entries"] if x["doi"]==w.DOI)
        hist=next(x for x in inventory()[0] if x["doi"]==w.DOI and x["in_fixed_24"])
        for fr,fm,fh in ((dict(row,label="forged"),raw,hist),
                         (row,dict(raw,scope="forged"),hist),
                         (row,raw,dict(hist,doi="forged"))):
            with self.assertRaises(ValueError):
                w.load_liu_pwm_epoch_projection("x",w.RESULT_SHA,"y",fr,fm,fh)
        forged=copy.deepcopy(c)
        next(x for x in forged["entries"] if x["doi"]==w.DOI)["gates"]["native"]="pass"
        with self.assertRaises(ValueError):
            render_catalog(forged,include_historical=True,liu_pwm_epoch_evidence=("x",w.RESULT_SHA,"y"))

    @unittest.skipUnless(PDF and RESULT,"exact source and result")
    def test_actual(self):
        c=catalog()
        opts=dict(include_historical=True,frontier_evidence_index=True)
        before=render_catalog(c,**opts)
        with patch.object(w.b,"run",side_effect=AssertionError), patch.object(
                w.b.prior,"run",side_effect=AssertionError):
            page=render_catalog(c,liu_pwm_epoch_evidence=(RESULT,w.RESULT_SHA,PDF),**opts)
        tag='<section class="local-paper-evidence" data-local-evidence="liu-test2-pwm-epoch">'
        i=page.index(tag)
        j=page.index("</section>",i)+len("</section>")
        # Existing loaded-evidence banner changes only outside the article.
        pattern=r'<article\b[^>]*id="([^"]+)"[^>]*>.*?</article>'
        def articles(v):
            return {m.group(1):m.group(0) for m in re.finditer(pattern,v,re.S)}
        self.assertEqual(articles(page[:i]+page[j:]),articles(before))
        for phrase in ("600万","24,240","候选计算、最后已发布、当前施加",
                       "0.00036615","5.952227°/.545445s","完整误差峰值"):
            self.assertIn(phrase,page[i:j])
        self.assertEqual(page.count('data-historical-gate="'),240)
        self.assertEqual(page.count('data-frontier-unknown="1"'),546)
        self.assertNotIn(PDF,page[i:j])
        self.assertNotIn(RESULT,page[i:j])
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"bad.json"
            p.write_bytes(Path(RESULT).read_bytes()+b" ")
            link=Path(d)/"link.json"
            link.symlink_to(Path(RESULT).absolute())
            for opt in ((p,w.RESULT_SHA,PDF),(link,w.RESULT_SHA,PDF),
                        (RESULT,"0"*64,PDF),(RESULT,w.RESULT_SHA,p)):
                with self.assertRaises(ValueError):
                    render_catalog(c,include_historical=True,liu_pwm_epoch_evidence=opt)

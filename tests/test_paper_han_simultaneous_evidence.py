import copy
import os
import re
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from oeal.paper_experiments import catalog, load_manifest
from tools.workbench import paper_han_full_adrc_evidence as old
from tools.workbench import paper_han_simultaneous_evidence as w
from tools.workbench.paper_experiments import render_catalog

RESULT=os.getenv("OEAL_HAN_SIMULTANEOUS_RESULT")


class HanSimultaneousPanel(unittest.TestCase):
    def test_default_and_wrong(self):
        c=catalog()
        with patch.object(w,"load_han_simultaneous_projection",side_effect=AssertionError):
            page=render_catalog(c,include_historical=True)
        self.assertNotIn('data-local-evidence="han-simultaneous"',page)
        for opt in (("x",),("a",""),("a","b","c")):
            with self.assertRaises(ValueError):
                render_catalog(c,include_historical=True,han_simultaneous_evidence=opt)
        row=next(x for x in c["entries"] if x["doi"]==w.DOI)
        raw=next(x for x in load_manifest()["entries"] if x["doi"]==w.DOI)
        for fr,fm in ((dict(row,label="forged"),raw),(row,dict(raw,scope="forged"))):
            with self.assertRaises(ValueError):
                w.load_han_simultaneous_projection("x",w.RESULT_SHA,fr,fm)
        forged=copy.deepcopy(c)
        next(x for x in forged["entries"] if x["doi"]==w.DOI)["gates"]["native"]="pass"
        with self.assertRaises(ValueError):
            render_catalog(c,include_historical=True,han_simultaneous_evidence=("x",w.RESULT_SHA))

    @unittest.skipUnless(RESULT,"exact reviewed aggregate")
    def test_actual(self):
        c=catalog()
        opts=dict(include_historical=True,frontier_evidence_index=True)
        before=render_catalog(c,**opts)
        with patch.object(w.b,"run",side_effect=AssertionError),patch.object(
                w.b.prior,"run",side_effect=AssertionError):
            page=render_catalog(c,han_simultaneous_evidence=(RESULT,w.RESULT_SHA),**opts)
        tag='<section class="local-paper-evidence" data-local-evidence="han-simultaneous">'
        i=page.index(tag)
        j=page.index("</section>",i)+len("</section>")
        pattern=r'<article\b[^>]*id="([^"]+)"[^>]*>.*?</article>'
        def arts(s):
            return {v.group(1):v.group(0) for v in re.finditer(pattern,s,re.S)}
        self.assertEqual(arts(page[:i]+page[j:]),arts(before))
        for phrase in ("12,003","3896","0.038","2.412s","非作者时序"):
            self.assertIn(phrase,page[i:j])
        self.assertEqual(page.count('data-historical-gate="'),240)
        self.assertEqual(page.count('data-frontier-unknown="1"'),546)
        self.assertNotIn(RESULT,page[i:j])
        # Coexistence wiring only: prior actual source PDF unavailable; no fake evidence delivered.
        with patch.object(old,"load_han_full_adrc_projection",return_value={}),patch.object(
                old,"render_local_han_full_adrc",return_value="<section>prior fixture</section>"):
            combined=render_catalog(c,han_evidence=("a","b","c"),
                                    han_simultaneous_evidence=(RESULT,w.RESULT_SHA),**opts)
        self.assertIn("<section>prior fixture</section>"+tag,combined)
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"bad.json"
            p.write_bytes(Path(RESULT).read_bytes()+b" ")
            link=Path(d)/"link.json"
            link.symlink_to(Path(RESULT).absolute())
            for option in ((p,w.RESULT_SHA),(link,w.RESULT_SHA),(RESULT,"0"*64)):
                with self.assertRaises(ValueError):
                    render_catalog(c,include_historical=True,han_simultaneous_evidence=option)

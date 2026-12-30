"""Exact Wang SSFM aggregate binding and negative controls."""
import json
import os
import tempfile
import unittest
from pathlib import Path

from test_paper_lc_evidence import PanelParser

from benchmarks import frontier_wang_ssfm as w
from tools.workbench.paper_wang_ssfm_evidence import (
    DOI,
    ENTRY,
    REVIEWED_CODE_SHA,
    REVIEWED_RESULT_SHA,
    _json,
    load_wang_ssfm_projection,
    render_local_wang_ssfm,
)


def row():
    return dict(doi=DOI, input_policy="operator_local", intake_cohort="frontier_dec30",
                entrypoint=dict(path=ENTRY, sha256=REVIEWED_CODE_SHA))


class WangPanelUnit(unittest.TestCase):
    def test_hash_duplicate_json(self):
        with self.assertRaisesRegex(ValueError,"duplicate"):
            _json(b'{"a":1,"a":2}')
        with self.assertRaisesRegex(ValueError,"reviewed Wang SSFM result identity"):
            load_wang_ssfm_projection("missing","0"*64,"missing",row())

    def test_wrong_catalog(self):
        for key,value in (("doi","wrong"),("input_policy","bundled")):
            r=row()
            r[key]=value
            with self.assertRaisesRegex(ValueError,"catalog"):
                load_wang_ssfm_projection("missing",REVIEWED_RESULT_SHA,"missing",r)
        r=row()
        r["entrypoint"]["sha256"]="0"*64
        with self.assertRaisesRegex(ValueError,"entrypoint bytes"):
            load_wang_ssfm_projection("missing",REVIEWED_RESULT_SHA,"missing",r)


@unittest.skipUnless(os.getenv("OEAL_WANG_SSFM_RESULT") and os.getenv("OEAL_WANG_SSFM_PDF"),
                     "reviewed operator-local result and PDF required")
class WangPanelActual(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.result=Path(os.environ["OEAL_WANG_SSFM_RESULT"]).resolve()
        cls.pdf=Path(os.environ["OEAL_WANG_SSFM_PDF"]).resolve()

    def load(self):
        return load_wang_ssfm_projection(self.result,REVIEWED_RESULT_SHA,self.pdf,row())

    def test_panel(self):
        page=render_local_wang_ssfm(self.load())
        self.assertEqual(page,render_local_wang_ssfm(self.load()))
        for term in (
            "CC BY-ND 4.0","不分发原图","0.864380363","0.997796095","0.161501211",
            "1/16","10/16","2/16","2.08318e+18","22.2135","316.228","728",
            "1280","0.0712944","0.142589","0.035995","0.27→0.25°","19.35→8.59 mA",
            "不宣称原科研完整验收或独立硬件验证","不认定论文错误",
        ):
            self.assertIn(term,page)
        self.assertNotIn(str(self.result),page)
        self.assertNotIn(str(self.pdf),page)
        self.assertNotIn("<img",page)
        self.assertNotIn("<svg",page)
        self.assertNotIn("base64",page)
        parser=PanelParser()
        parser.feed('<article id="wang-ssfm">'+page+"</article>")
        self.assertEqual(parser.panels,["wang-ssfm"])
        self.assertFalse(parser.active)

    def test_resealed_and_linked(self):
        r=json.loads(self.result.read_bytes())
        r["hardware_acceptance"]=True
        raw=(json.dumps(r,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"wrong.json"
            p.write_bytes(raw)
            with self.assertRaisesRegex(ValueError,"aggregate result identity"):
                load_wang_ssfm_projection(p,REVIEWED_RESULT_SHA,self.pdf,row())
            with self.assertRaisesRegex(ValueError,"reviewed Wang SSFM result identity"):
                load_wang_ssfm_projection(p,w.sha(raw),self.pdf,row())
            linked=Path(d)/"linked.json"
            linked.symlink_to(self.result)
            with self.assertRaises(ValueError):
                load_wang_ssfm_projection(linked,REVIEWED_RESULT_SHA,self.pdf,row())

    def test_wrong_pdf_and_linked_source(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"wrong.pdf"
            p.write_bytes(b"wrong")
            with self.assertRaisesRegex(ValueError,"wrong exact Wang PDF"):
                load_wang_ssfm_projection(self.result,REVIEWED_RESULT_SHA,p,row())
            linked=Path(d)/"linked.pdf"
            linked.symlink_to(self.pdf)
            with self.assertRaises(ValueError):
                load_wang_ssfm_projection(self.result,REVIEWED_RESULT_SHA,linked,row())

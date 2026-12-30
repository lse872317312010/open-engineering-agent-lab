import json
import os
import tempfile
import unittest
from pathlib import Path

from test_paper_lc_evidence import PanelParser

from benchmarks import frontier_hu_mfpdsc as hu
from tools.workbench.paper_hu_mfpdsc_evidence import (
    CODE_SHA,
    DOI,
    ENTRY,
    RESULT_SHA,
    _json,
    load_hu_mfpdsc_projection,
    render_local_hu_mfpdsc,
)


def row():
    return dict(doi=DOI,input_policy="operator_local",intake_cohort="frontier_dec30",
                entrypoint=dict(path=ENTRY,sha256=CODE_SHA))


class HuPanelUnit(unittest.TestCase):
    def test_duplicate_and_hash(self):
        with self.assertRaisesRegex(ValueError,"duplicate"):
            _json(b'{"a":1,"a":2}')
        with self.assertRaisesRegex(ValueError,"reviewed Hu MFPDSC result identity"):
            load_hu_mfpdsc_projection("missing","0"*64,"missing",row())

    def test_wrong_catalog(self):
        for key,value in (("doi","wrong"),("input_policy","bundled")):
            r=row()
            r[key]=value
            with self.assertRaisesRegex(ValueError,"catalog"):
                load_hu_mfpdsc_projection("missing",RESULT_SHA,"missing",r)
        r=row()
        r["entrypoint"]["sha256"]="0"*64
        with self.assertRaisesRegex(ValueError,"entrypoint bytes"):
            load_hu_mfpdsc_projection("missing",RESULT_SHA,"missing",r)


@unittest.skipUnless(os.getenv("OEAL_HU_MFPDSC_RESULT") and os.getenv("OEAL_HU_MFPDSC_PDF"),
                     "reviewed local result and PDF")
class HuPanelActual(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.result=Path(os.environ["OEAL_HU_MFPDSC_RESULT"]).resolve()
        cls.pdf=Path(os.environ["OEAL_HU_MFPDSC_PDF"]).resolve()

    def load(self):
        return load_hu_mfpdsc_projection(self.result,RESULT_SHA,self.pdf,row())

    def test_render(self):
        out=render_local_hu_mfpdsc(self.load())
        self.assertEqual(out,render_local_hu_mfpdsc(self.load()))
        for term in (
            "51,605,533","728.5","681.2","797.1","24/24","7.8% vs 正文4.7%",
            "1.4742729","1.11803","0&lt;Kz&lt;2","143","1144","1.46305","1.67277",
            "1.08078e-08","20V","原文报告稳定实验","不宣称原控制器完整复现或独立硬件验证",
        ):
            self.assertIn(term,out)
        self.assertNotIn(str(self.pdf),out)
        self.assertNotIn(str(self.result),out)
        self.assertNotIn("<img",out)
        self.assertNotIn("<svg",out)
        self.assertNotIn("base64",out)
        parser=PanelParser()
        parser.feed('<article id="hu">'+out+"</article>")
        self.assertEqual(parser.panels,["hu"])
        self.assertFalse(parser.active)

    def test_resealed_linked_result(self):
        d=json.loads(self.result.read_bytes())
        d["hardware_acceptance"]=True
        raw=(json.dumps(d,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/"wrong.json"
            p.write_bytes(raw)
            with self.assertRaisesRegex(ValueError,"aggregate result identity"):
                load_hu_mfpdsc_projection(p,RESULT_SHA,self.pdf,row())
            with self.assertRaisesRegex(ValueError,"reviewed Hu MFPDSC result identity"):
                load_hu_mfpdsc_projection(p,hu.sha(raw),self.pdf,row())
            p=Path(tmp)/"linked.json"
            p.symlink_to(self.result)
            with self.assertRaises(ValueError):
                load_hu_mfpdsc_projection(p,RESULT_SHA,self.pdf,row())

    def test_wrong_and_linked_pdf(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/"wrong.pdf"
            p.write_bytes(b"wrong")
            with self.assertRaisesRegex(ValueError,"wrong exact Hu MFPDSC PDF size"):
                load_hu_mfpdsc_projection(self.result,RESULT_SHA,p,row())
            with p.open("wb") as f:
                f.truncate(hu.PDF_BYTES)
            with self.assertRaisesRegex(ValueError,"wrong exact Hu MFPDSC PDF identity"):
                load_hu_mfpdsc_projection(self.result,RESULT_SHA,p,row())
            p=Path(tmp)/"linked.pdf"
            p.symlink_to(self.pdf)
            with self.assertRaises(ValueError):
                load_hu_mfpdsc_projection(self.result,RESULT_SHA,p,row())

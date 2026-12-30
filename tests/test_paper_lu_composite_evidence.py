import json
import os
import tempfile
import unittest
from pathlib import Path

from test_paper_lc_evidence import PanelParser

from benchmarks import frontier_lu_composite as l
from tools.workbench.paper_lu_composite_evidence import (
    CODE_SHA,
    DOI,
    ENTRY,
    RESULT_SHA,
    _json,
    load_lu_composite_projection,
    render_local_lu_composite,
)


def row():
    return dict(doi=DOI,input_policy="operator_local",intake_cohort="frontier_dec30",
                entrypoint=dict(path=ENTRY,sha256=CODE_SHA,module="benchmarks.frontier_lu_composite"))


class LuPanelUnit(unittest.TestCase):
    def test_wrong_identity(self):
        with self.assertRaisesRegex(ValueError,"duplicate"):
            _json(b'{"a":1,"a":2}')
        with self.assertRaisesRegex(ValueError,"reviewed Lu composite result"):
            load_lu_composite_projection("missing","0"*64,"missing",row())

    def test_wrong_catalog(self):
        for k,v in (("doi","wrong"),("input_policy","bundled"),("intake_cohort","fixed")):
            r=row()
            r[k]=v
            with self.assertRaisesRegex(ValueError,"catalog identity"):
                load_lu_composite_projection("missing",RESULT_SHA,"missing",r)
        for k,v in (("sha256","0"*64),("path","wrong"),("module","wrong")):
            r=row()
            r["entrypoint"][k]=v
            with self.assertRaisesRegex(ValueError,"catalog entrypoint"):
                load_lu_composite_projection("missing",RESULT_SHA,"missing",r)


@unittest.skipUnless(os.getenv("OEAL_LU_COMPOSITE_RESULT") and os.getenv("OEAL_LU_COMPOSITE_PDF"),
                     "reviewed operator-local PDF and result required")
class LuPanelActual(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.result=Path(os.environ["OEAL_LU_COMPOSITE_RESULT"]).resolve()
        cls.pdf=Path(os.environ["OEAL_LU_COMPOSITE_PDF"]).resolve()

    def load(self):
        return load_lu_composite_projection(self.result,RESULT_SHA,self.pdf,row())

    def test_render(self):
        out=render_local_lu_composite(self.load())
        self.assertEqual(out,render_local_lu_composite(self.load()))
        for term in ("CC BY-NC-ND","380 V（不是直流母线电压）","5/12","4/4共频列",
                     "22.30338","14.0498","314.1334","0.6447499","0.01105074",
                     "3.005511","224.1432","203.075","0.2692582","省q电压误差",
                     "零稳态误差","拒绝","无原作者完整速度闭环、科学或独立硬件验收"):
            self.assertIn(term,out)
        for x in (str(self.pdf),str(self.result),"<img","<svg","base64","<script"):
            self.assertNotIn(x,out)
        parser=PanelParser()
        parser.feed('<article id="lu">'+out+"</article>")
        self.assertEqual(parser.panels,["lu"])
        self.assertFalse(parser.active)

    def test_wrong_linked_result(self):
        report=json.loads(self.result.read_bytes())
        report["hardware_acceptance"]=True
        raw=(json.dumps(report,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/"wrong.json"
            p.write_bytes(raw)
            with self.assertRaisesRegex(ValueError,"aggregate identity"):
                load_lu_composite_projection(p,RESULT_SHA,self.pdf,row())
            with self.assertRaisesRegex(ValueError,"reviewed Lu composite result"):
                load_lu_composite_projection(p,l.sha(raw),self.pdf,row())
            p=Path(tmp)/"linked.json"
            p.symlink_to(self.result)
            with self.assertRaises(ValueError):
                load_lu_composite_projection(p,RESULT_SHA,self.pdf,row())

    def test_wrong_linked_pdf(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/"wrong.pdf"
            p.write_bytes(b"wrong")
            with self.assertRaisesRegex(ValueError,"PDF path/size"):
                load_lu_composite_projection(self.result,RESULT_SHA,p,row())
            with p.open("wb") as f:
                f.write(b"%PDF-")
                f.truncate(l.PDF_BYTES)
            with self.assertRaisesRegex(ValueError,"PDF identity"):
                load_lu_composite_projection(self.result,RESULT_SHA,p,row())
            p=Path(tmp)/"linked.pdf"
            p.symlink_to(self.pdf)
            with self.assertRaises(ValueError):
                load_lu_composite_projection(self.result,RESULT_SHA,p,row())


if __name__=="__main__":
    unittest.main()

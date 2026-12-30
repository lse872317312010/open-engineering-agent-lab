import json
import os
import tempfile
import unittest
from pathlib import Path

from test_paper_lc_evidence import PanelParser

from benchmarks import frontier_chen_idv as c
from tools.workbench.paper_chen_idv_evidence import (
    CODE_SHA,
    DOI,
    ENTRY,
    RESULT_SHA,
    _json,
    load_chen_idv_projection,
    render_local_chen_idv,
)


def row():
    return dict(doi=DOI,input_policy="operator_local",intake_cohort="frontier_dec30",
                entrypoint=dict(path=ENTRY,sha256=CODE_SHA,module="benchmarks.frontier_chen_idv"))


class IDVPanelUnit(unittest.TestCase):
    def test_wrong_identity(self):
        with self.assertRaisesRegex(ValueError,"duplicate"):
            _json(b'{"a":1,"a":2}')
        with self.assertRaisesRegex(ValueError,"reviewed IDV result"):
            load_chen_idv_projection("missing","0"*64,"missing",row())

    def test_wrong_catalog(self):
        for k,v in (("doi","wrong"),("input_policy","bundled"),("intake_cohort","fixed")):
            r=row()
            r[k]=v
            with self.assertRaisesRegex(ValueError,"catalog identity"):
                load_chen_idv_projection("missing",RESULT_SHA,"missing",r)
        for k,v in (("sha256","0"*64),("path","wrong"),("module","wrong")):
            r=row()
            r["entrypoint"][k]=v
            with self.assertRaisesRegex(ValueError,"catalog entrypoint"):
                load_chen_idv_projection("missing",RESULT_SHA,"missing",r)


@unittest.skipUnless(os.getenv("OEAL_CHEN_IDV_RESULT") and os.getenv("OEAL_CHEN_IDV_PDF"),
                     "reviewed operator-local PDF and result required")
class IDVPanelActual(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.result=Path(os.environ["OEAL_CHEN_IDV_RESULT"]).resolve()
        cls.pdf=Path(os.environ["OEAL_CHEN_IDV_PDF"]).resolve()

    def load(self):
        return load_chen_idv_projection(self.result,RESULT_SHA,self.pdf,row())

    def test_render(self):
        out=render_local_chen_idv(self.load())
        self.assertEqual(out,render_local_chen_idv(self.load()))
        for term in ("表3仿真","表4硬件","16.57","8.45","9.15","2880","1440","156点","54点",
                     "24.015987","25.494503","23.736089","0.76811187","0.93386835",
                     "0.079635733","144","432","3456","906","1974","0.036918932",
                     "不是晶体管开关动作","无原作者完整闭环、科学或独立硬件验收"):
            self.assertIn(term,out)
        for x in (str(self.pdf),str(self.result),"<img","<svg","base64"):
            self.assertNotIn(x,out)
        parser=PanelParser()
        parser.feed('<article id="idv">'+out+"</article>")
        self.assertEqual(parser.panels,["idv"])
        self.assertFalse(parser.active)

    def test_wrong_linked_result(self):
        report=json.loads(self.result.read_bytes())
        report["hardware_acceptance"]=True
        raw=(json.dumps(report,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/"wrong.json"
            p.write_bytes(raw)
            with self.assertRaisesRegex(ValueError,"aggregate identity"):
                load_chen_idv_projection(p,RESULT_SHA,self.pdf,row())
            with self.assertRaisesRegex(ValueError,"reviewed IDV result"):
                load_chen_idv_projection(p,c.sha(raw),self.pdf,row())
            p=Path(tmp)/"linked.json"
            p.symlink_to(self.result)
            with self.assertRaises(ValueError):
                load_chen_idv_projection(p,RESULT_SHA,self.pdf,row())

    def test_wrong_linked_pdf(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/"wrong.pdf"
            p.write_bytes(b"wrong")
            with self.assertRaisesRegex(ValueError,"PDF path/size"):
                load_chen_idv_projection(self.result,RESULT_SHA,p,row())
            with p.open("wb") as f:
                f.write(b"%PDF-")
                f.truncate(c.PDF_BYTES)
            with self.assertRaisesRegex(ValueError,"PDF identity"):
                load_chen_idv_projection(self.result,RESULT_SHA,p,row())
            p=Path(tmp)/"linked.pdf"
            p.symlink_to(self.pdf)
            with self.assertRaises(ValueError):
                load_chen_idv_projection(self.result,RESULT_SHA,p,row())


if __name__=="__main__":
    unittest.main()

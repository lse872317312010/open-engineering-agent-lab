import json
import os
import tempfile
import unittest
from pathlib import Path

from test_paper_lc_evidence import PanelParser

from benchmarks import frontier_lisinski_pvvs as p
from tools.workbench.paper_lisinski_pvvs_evidence import (
    CODE_SHA,
    DOI,
    ENTRY,
    RESULT_SHA,
    _json,
    load_lisinski_pvvs_projection,
    render_local_lisinski_pvvs,
)


def row():
    return dict(doi=DOI,input_policy="operator_local",intake_cohort="frontier_dec30",
                entrypoint=dict(path=ENTRY,sha256=CODE_SHA,module="benchmarks.frontier_lisinski_pvvs"))


class PVVSPanelUnit(unittest.TestCase):
    def test_wrong_identity(self):
        with self.assertRaisesRegex(ValueError,"duplicate"):
            _json(b'{"a":1,"a":2}')
        with self.assertRaisesRegex(ValueError,"reviewed PVVS result"):
            load_lisinski_pvvs_projection("missing","0"*64,"missing",row())

    def test_wrong_catalog(self):
        for k,v in (("doi","wrong"),("input_policy","bundled"),("intake_cohort","fixed")):
            r=row()
            r[k]=v
            with self.assertRaisesRegex(ValueError,"catalog identity"):
                load_lisinski_pvvs_projection("missing",RESULT_SHA,"missing",r)
        for k,v in (("sha256","0"*64),("path","wrong"),("module","wrong")):
            r=row()
            r["entrypoint"][k]=v
            with self.assertRaisesRegex(ValueError,"catalog entrypoint"):
                load_lisinski_pvvs_projection("missing",RESULT_SHA,"missing",r)


@unittest.skipUnless(os.getenv("OEAL_LISINSKI_PVVS_RESULT") and os.getenv("OEAL_LISINSKI_PVVS_PDF"),
                     "reviewed operator-local PDF and result required")
class PVVSPanelActual(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.result=Path(os.environ["OEAL_LISINSKI_PVVS_RESULT"]).resolve()
        cls.pdf=Path(os.environ["OEAL_LISINSKI_PVVS_PDF"]).resolve()

    def load(self):
        return load_lisinski_pvvs_projection(self.result,RESULT_SHA,self.pdf,row())

    def test_render(self):
        out=render_local_lisinski_pvvs(self.load())
        self.assertEqual(out,render_local_lisinski_pvvs(self.load()))
        for term in ("31.26","800 kHz","0.31 A","0.23 A","141.4214","-0.006009449",
                     "-0.6009449","-0.5983779","76.32","9600","38400","0.6707766",
                     "1.664447","measured_k","predicted_k1","冻结ζ","候选时刻",
                     "零跟踪误差时全部为零","低波动不等于零偏差",
                     "无原作者完整闭环、科学或独立硬件验收"):
            self.assertIn(term,out)
        for x in (str(self.pdf),str(self.result),"<img","<svg","base64"):
            self.assertNotIn(x,out)
        parser=PanelParser()
        parser.feed('<article id="pvvs">'+out+"</article>")
        self.assertEqual(parser.panels,["pvvs"])
        self.assertFalse(parser.active)

    def test_resealed_linked_result(self):
        data=json.loads(self.result.read_bytes())
        data["hardware_acceptance"]=True
        raw=(json.dumps(data,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/"wrong.json"
            path.write_bytes(raw)
            with self.assertRaisesRegex(ValueError,"aggregate identity"):
                load_lisinski_pvvs_projection(path,RESULT_SHA,self.pdf,row())
            with self.assertRaisesRegex(ValueError,"reviewed PVVS result"):
                load_lisinski_pvvs_projection(path,p.sha(raw),self.pdf,row())
            path=Path(tmp)/"linked.json"
            path.symlink_to(self.result)
            with self.assertRaises(ValueError):
                load_lisinski_pvvs_projection(path,RESULT_SHA,self.pdf,row())

    def test_wrong_linked_pdf(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/"wrong.pdf"
            path.write_bytes(b"wrong")
            with self.assertRaisesRegex(ValueError,"PDF size/path"):
                load_lisinski_pvvs_projection(self.result,RESULT_SHA,path,row())
            with path.open("wb") as f:
                f.write(b"%PDF-")
                f.truncate(p.PDF_BYTES)
            with self.assertRaisesRegex(ValueError,"PDF identity"):
                load_lisinski_pvvs_projection(self.result,RESULT_SHA,path,row())
            path=Path(tmp)/"linked.pdf"
            path.symlink_to(self.pdf)
            with self.assertRaises(ValueError):
                load_lisinski_pvvs_projection(self.result,RESULT_SHA,path,row())


if __name__=="__main__":
    unittest.main()

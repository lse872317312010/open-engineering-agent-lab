import json
import os
import tempfile
import unittest
from pathlib import Path

from test_paper_lc_evidence import PanelParser

from benchmarks import frontier_wang_fps as w
from tools.workbench.paper_wang_fps_evidence import (
    CODE_SHA,
    DOI,
    ENTRY,
    RESULT_SHA,
    _json,
    load_wang_fps_projection,
    render_local_wang_fps,
)


def row():
    return dict(doi=DOI,input_policy="operator_local",intake_cohort="frontier_dec30",
                entrypoint=dict(path=ENTRY,sha256=CODE_SHA,module="benchmarks.frontier_wang_fps"))


class WangPanelUnit(unittest.TestCase):
    def test_wrong_identity(self):
        with self.assertRaisesRegex(ValueError,"duplicate"):
            _json(b'{"a":1,"a":2}')
        with self.assertRaisesRegex(ValueError,"reviewed Wang FPS result"):
            load_wang_fps_projection("missing","0"*64,"missing",row())

    def test_wrong_catalog(self):
        for key,value in (("doi","wrong"),("input_policy","bundled"),
                          ("intake_cohort","fixed")):
            r=row()
            r[key]=value
            with self.assertRaisesRegex(ValueError,"catalog identity"):
                load_wang_fps_projection("missing",RESULT_SHA,"missing",r)
        for key,value in (("sha256","0"*64),("path","wrong"),("module","wrong")):
            r=row()
            r["entrypoint"][key]=value
            with self.assertRaisesRegex(ValueError,"catalog entrypoint"):
                load_wang_fps_projection("missing",RESULT_SHA,"missing",r)


@unittest.skipUnless(os.getenv("OEAL_WANG_FPS_RESULT") and os.getenv("OEAL_WANG_FPS_PDF"),
                     "reviewed operator-local result and PDF required")
class WangPanelActual(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.result=Path(os.environ["OEAL_WANG_FPS_RESULT"]).resolve()
        cls.pdf=Path(os.environ["OEAL_WANG_FPS_PDF"]).resolve()

    def load(self):
        return load_wang_fps_projection(self.result,RESULT_SHA,self.pdf,row())

    def test_render(self):
        out=render_local_wang_fps(self.load())
        self.assertEqual(out,render_local_wang_fps(self.load()))
        for term in ("24.504","61.26","101.61","39.7107","68.75","0.074→0.075",
                     "41120","1028","0.1407306","0.0007669904","3.140826",
                     "0.7846312","198.5294","1.467449","640","0.16793","3.141562",
                     "实际实验4 kHz","假设10 kHz","已知真实导数","不等于作者系统不稳定",
                     "无原作者完整控制器、科学或独立硬件验收"):
            self.assertIn(term,out)
        for x in (str(self.pdf),str(self.result),"<img","<svg","base64"):
            self.assertNotIn(x,out)
        p=PanelParser()
        p.feed('<article id="wang">'+out+"</article>")
        self.assertEqual(p.panels,["wang"])
        self.assertFalse(p.active)

    def test_resealed_linked_result(self):
        d=json.loads(self.result.read_bytes())
        d["hardware_acceptance"]=True
        raw=(json.dumps(d,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/"wrong.json"
            p.write_bytes(raw)
            with self.assertRaisesRegex(ValueError,"aggregate identity"):
                load_wang_fps_projection(p,RESULT_SHA,self.pdf,row())
            with self.assertRaisesRegex(ValueError,"reviewed Wang FPS result"):
                load_wang_fps_projection(p,w.sha(raw),self.pdf,row())
            p=Path(tmp)/"linked.json"
            p.symlink_to(self.result)
            with self.assertRaises(ValueError):
                load_wang_fps_projection(p,RESULT_SHA,self.pdf,row())

    def test_wrong_linked_pdf(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/"wrong.pdf"
            p.write_bytes(b"wrong")
            with self.assertRaisesRegex(ValueError,"PDF path/size"):
                load_wang_fps_projection(self.result,RESULT_SHA,p,row())
            with p.open("wb") as f:
                f.truncate(w.PDF_BYTES)
            with self.assertRaisesRegex(ValueError,"PDF identity"):
                load_wang_fps_projection(self.result,RESULT_SHA,p,row())
            p=Path(tmp)/"linked.pdf"
            p.symlink_to(self.pdf)
            with self.assertRaises(ValueError):
                load_wang_fps_projection(self.result,RESULT_SHA,p,row())


if __name__=="__main__":
    unittest.main()

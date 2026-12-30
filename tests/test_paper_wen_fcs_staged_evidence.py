import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from test_paper_lc_evidence import PanelParser

from benchmarks import wen_fcs_staged as w
from tools.workbench.paper_wen_fcs_staged_evidence import (
    DOI,
    ENTRY,
    ENTRY_SHA,
    RESULT_SHA,
    _json,
    load_wen_fcs_staged_projection,
    render_local_wen_fcs_staged,
)


def row():
    return dict(doi=DOI,input_policy="bundled",source_status="source_equations_transcription",
                intake_cohort="frontier_dec30",
                entrypoint=dict(path=ENTRY,sha256=ENTRY_SHA,module="benchmarks.frontier_wen_rls"))


class WenStagedPanelUnit(unittest.TestCase):
    def test_wrong_identity(self):
        with self.assertRaisesRegex(ValueError,"duplicate"):
            _json(b'{"a":1,"a":2}')
        with self.assertRaisesRegex(ValueError,"reviewed Wen staged result"):
            load_wen_fcs_staged_projection("missing","0"*64,"missing",row())

    def test_wrong_catalog_and_core(self):
        for key,v in (("doi","wrong"),("input_policy","operator_local"),
                      ("source_status","wrong"),("intake_cohort","fixed")):
            r=row()
            r[key]=v
            with self.assertRaisesRegex(ValueError,"catalog identity"):
                load_wen_fcs_staged_projection("missing",RESULT_SHA,"missing",r)
        for key,v in (("sha256","0"*64),("path","wrong"),("module","wrong")):
            r=row()
            r["entrypoint"][key]=v
            with self.assertRaisesRegex(ValueError,"canonical entrypoint"):
                load_wen_fcs_staged_projection("missing",RESULT_SHA,"missing",r)
        with patch.dict(w.CORE,{"src/oeal/transforms.py":"0"*64}):
            with self.assertRaisesRegex(ValueError,"native core identity"):
                load_wen_fcs_staged_projection("missing",RESULT_SHA,"missing",row())

    def test_parent_race(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d).resolve()
            sub=root/"sub"
            sub.mkdir()
            old=root/"old"

            def change(_):
                sub.rename(old)
                sub.mkdir()
                return {"v":1}

            with patch.object(w,"run",side_effect=change):
                with self.assertRaisesRegex(ValueError,"parent changed"):
                    w.publish(root/"source",sub/"out.json")
            self.assertFalse(list(old.iterdir()))
            self.assertFalse(list(sub.iterdir()))


@unittest.skipUnless(os.getenv("OEAL_WEN_FCS_RESULT") and os.getenv("OEAL_WEN_FCS_PDF"),
                     "reviewed operator-local PDF/result required")
class WenStagedPanelActual(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.result=Path(os.environ["OEAL_WEN_FCS_RESULT"]).resolve()
        cls.pdf=Path(os.environ["OEAL_WEN_FCS_PDF"]).resolve()

    def load(self):
        return load_wen_fcs_staged_projection(self.result,RESULT_SHA,self.pdf,row())

    def test_render(self):
        out=render_local_wen_fcs_staged(self.load())
        self.assertEqual(out,render_local_wen_fcs_staged(self.load()))
        for term in ("160002","320004","32002","10001","4000/4000","拒绝后缺失",
                     "模型−真实","[10.8, -19.85]","[-20, 10]","标签互换假设",
                     "中段正文 d≈+5 mH，显示 d≈−5 mH","0/.9","0.9048",
                     "噪声端口未绑定","150 V 条件",
                     "3.1081→3.24","0.658","再基准","原数据 0 行","硬件/科学验收"):
            self.assertIn(term,out)
        for term in (str(self.pdf),str(self.result),"<img","<svg","base64","<script"):
            self.assertNotIn(term,out)
        parser=PanelParser()
        parser.feed('<article id="wen">'+out+"</article>")
        self.assertEqual(parser.panels,["wen"])
        self.assertFalse(parser.active)

    def test_wrong_linked_result(self):
        r=json.loads(self.result.read_bytes())
        r["hardware_acceptance"]=True
        raw=(json.dumps(r,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"wrong.json"
            p.write_bytes(raw)
            with self.assertRaisesRegex(ValueError,"aggregate identity"):
                load_wen_fcs_staged_projection(p,RESULT_SHA,self.pdf,row())
            with self.assertRaisesRegex(ValueError,"reviewed Wen staged result"):
                load_wen_fcs_staged_projection(p,w.sha(raw),self.pdf,row())
            link=Path(d)/"linked.json"
            link.symlink_to(self.result)
            with self.assertRaises(ValueError):
                load_wen_fcs_staged_projection(link,RESULT_SHA,self.pdf,row())

    def test_wrong_linked_pdf(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"wrong.pdf"
            p.write_bytes(b"wrong")
            with self.assertRaisesRegex(ValueError,"PDF path/size"):
                load_wen_fcs_staged_projection(self.result,RESULT_SHA,p,row())
            with p.open("wb") as f:
                f.write(b"%PDF-")
                f.truncate(w.SOURCE_BYTES)
            with self.assertRaisesRegex(ValueError,"PDF identity"):
                load_wen_fcs_staged_projection(self.result,RESULT_SHA,p,row())
            link=Path(d)/"linked.pdf"
            link.symlink_to(self.pdf)
            with self.assertRaises(ValueError):
                load_wen_fcs_staged_projection(self.result,RESULT_SHA,link,row())


if __name__=="__main__":
    unittest.main()

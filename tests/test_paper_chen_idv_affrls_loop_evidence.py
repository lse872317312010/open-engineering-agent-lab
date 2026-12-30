import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from test_paper_lc_evidence import PanelParser

from benchmarks import chen_idv_affrls_loop as c
from tools.workbench.paper_chen_idv_affrls_loop_evidence import (
    DOI,
    ENTRY,
    ENTRY_SHA,
    RESULT_SHA,
    _json,
    load_chen_idv_affrls_loop_projection,
    render_local_chen_idv_affrls_loop,
)


def row():
    return dict(doi=DOI,input_policy="operator_local",source_status="exact_source_pdf_required",
                intake_cohort="frontier_dec30",
                entrypoint=dict(path=ENTRY,sha256=ENTRY_SHA,module="benchmarks.frontier_chen_idv"))


class ChenAffrlsPanelUnit(unittest.TestCase):
    def test_wrong_identity(self):
        with self.assertRaisesRegex(ValueError,"duplicate"):
            _json(b'{"a":1,"a":2}')
        with self.assertRaisesRegex(ValueError,"reviewed Chen AFFRLS result"):
            load_chen_idv_affrls_loop_projection("missing","0"*64,"missing",row())

    def test_wrong_catalog_and_core(self):
        for key,v in (("doi","wrong"),("input_policy","bundled"),
                      ("source_status","wrong"),("intake_cohort","fixed")):
            r=row()
            r[key]=v
            with self.assertRaisesRegex(ValueError,"catalog identity"):
                load_chen_idv_affrls_loop_projection("missing",RESULT_SHA,"missing",r)
        for key,v in (("sha256","0"*64),("path","wrong"),("module","wrong")):
            r=row()
            r["entrypoint"][key]=v
            with self.assertRaisesRegex(ValueError,"canonical entrypoint"):
                load_chen_idv_affrls_loop_projection("missing",RESULT_SHA,"missing",r)
        with patch.dict(c.CORE,{"src/oeal/transforms.py":"0"*64}):
            with self.assertRaisesRegex(ValueError,"core identity"):
                load_chen_idv_affrls_loop_projection("missing",RESULT_SHA,"missing",row())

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

            with patch.object(c,"run",side_effect=change):
                with self.assertRaisesRegex(ValueError,"parent changed"):
                    c.publish(root/"source",sub/"out.json")
            self.assertFalse(list(old.iterdir()))
            self.assertFalse(list(sub.iterdir()))


@unittest.skipUnless(os.getenv("OEAL_CHEN_AFFRLS_RESULT") and os.getenv("OEAL_CHEN_AFFRLS_PDF"),
                     "reviewed operator-local PDF/result required")
class ChenAffrlsPanelActual(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.result=Path(os.environ["OEAL_CHEN_AFFRLS_RESULT"]).resolve()
        cls.pdf=Path(os.environ["OEAL_CHEN_AFFRLS_PDF"]).resolve()

    def load(self):
        return load_chen_idv_affrls_loop_projection(self.result,RESULT_SHA,self.pdf,row())

    def test_render(self):
        out=render_local_chen_idv_affrls_loop(self.load())
        self.assertEqual(out,render_local_chen_idv_affrls_loop(self.load()))
        for term in ("16500","174000","5991","1193","未在线调用未来 Eq24 行",
                     "λmax=.995","ξ=γ","不是原作者","不可部署 oracle","99 个离线估计",
                     ".41665 V","字面 .15987 V","字面反而更小","不是作者公式错误的证明",
                     "采样转矩峰峰值","原作者 Table3 仿真与 Table4 硬件标签",
                     ".06213 Ω","原数据 0 行","硬件验收"):
            self.assertIn(term,out)
        for term in (str(self.pdf),str(self.result),"<img","<svg","base64","<script"):
            self.assertNotIn(term,out)
        parser=PanelParser()
        parser.feed('<article id="chen">'+out+"</article>")
        self.assertEqual(parser.panels,["chen"])
        self.assertFalse(parser.active)

    def test_wrong_linked_result(self):
        r=json.loads(self.result.read_bytes())
        r["hardware_acceptance"]=True
        raw=(json.dumps(r,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"wrong.json"
            p.write_bytes(raw)
            with self.assertRaisesRegex(ValueError,"aggregate identity"):
                load_chen_idv_affrls_loop_projection(p,RESULT_SHA,self.pdf,row())
            with self.assertRaisesRegex(ValueError,"reviewed Chen AFFRLS result"):
                load_chen_idv_affrls_loop_projection(p,c.sha(raw),self.pdf,row())
            link=Path(d)/"linked.json"
            link.symlink_to(self.result)
            with self.assertRaises(ValueError):
                load_chen_idv_affrls_loop_projection(link,RESULT_SHA,self.pdf,row())

    def test_wrong_linked_pdf(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"wrong.pdf"
            p.write_bytes(b"wrong")
            with self.assertRaisesRegex(ValueError,"PDF path/size"):
                load_chen_idv_affrls_loop_projection(self.result,RESULT_SHA,p,row())
            with p.open("wb") as stream:
                stream.write(b"%PDF-")
                stream.truncate(c.PDF_BYTES)
            with self.assertRaisesRegex(ValueError,"PDF identity"):
                load_chen_idv_affrls_loop_projection(self.result,RESULT_SHA,p,row())
            link=Path(d)/"linked.pdf"
            link.symlink_to(self.pdf)
            with self.assertRaises(ValueError):
                load_chen_idv_affrls_loop_projection(self.result,RESULT_SHA,link,row())


if __name__=="__main__":
    unittest.main()

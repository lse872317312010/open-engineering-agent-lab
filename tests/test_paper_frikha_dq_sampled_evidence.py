import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from test_paper_lc_evidence import PanelParser

from benchmarks import frikha_dq_sampled as f
from tools.workbench.paper_frikha_dq_sampled_evidence import (
    DOI,
    ENTRY,
    ENTRY_SHA,
    RESULT_SHA,
    _json,
    load_frikha_dq_sampled_projection,
    render_local_frikha_dq_sampled,
)


def row():
    return dict(doi=DOI,input_policy="bundled",source_status="source_equations_transcription",
                intake_cohort="frontier_dec30",
                entrypoint=dict(path=ENTRY,sha256=ENTRY_SHA,
                                module="benchmarks.frontier_frikha_table10"))


class FrikhaPanelUnit(unittest.TestCase):
    def test_wrong_identity(self):
        with self.assertRaisesRegex(ValueError,"duplicate"):
            _json(b'{"a":1,"a":2}')
        with self.assertRaisesRegex(ValueError,"reviewed Frikha sampled result"):
            load_frikha_dq_sampled_projection("missing","0"*64,"missing",row())

    def test_wrong_catalog_and_core(self):
        for key,v in (("doi","wrong"),("input_policy","operator_local"),
                      ("source_status","wrong"),("intake_cohort","fixed")):
            r=row()
            r[key]=v
            with self.assertRaisesRegex(ValueError,"catalog identity"):
                load_frikha_dq_sampled_projection("missing",RESULT_SHA,"missing",r)
        for key,v in (("sha256","0"*64),("path","wrong"),("module","wrong")):
            r=row()
            r["entrypoint"][key]=v
            with self.assertRaisesRegex(ValueError,"canonical entrypoint"):
                load_frikha_dq_sampled_projection("missing",RESULT_SHA,"missing",r)
        with patch.dict(f.CORE,{"src/oeal/paper_source.py":"0"*64}):
            with self.assertRaisesRegex(ValueError,"core identity"):
                load_frikha_dq_sampled_projection("missing",RESULT_SHA,"missing",row())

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

            with patch.object(f,"run",side_effect=change):
                with self.assertRaisesRegex(ValueError,"parent changed"):
                    f.publish(root/"source",sub/"out.json")
            self.assertFalse(list(old.iterdir()))
            self.assertFalse(list(sub.iterdir()))


@unittest.skipUnless(os.getenv("OEAL_FRIKHA_DQ_RESULT") and os.getenv("OEAL_FRIKHA_DQ_PDF"),
                     "reviewed operator-local PDF/result required")
class FrikhaPanelActual(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.result=Path(os.environ["OEAL_FRIKHA_DQ_RESULT"]).resolve()
        cls.pdf=Path(os.environ["OEAL_FRIKHA_DQ_PDF"]).resolve()

    def load(self):
        return load_frikha_dq_sampled_projection(self.result,RESULT_SHA,self.pdf,row())

    def test_render(self):
        out=render_local_frikha_dq_sampled(self.load())
        self.assertEqual(out,render_local_frikha_dq_sampled(self.load()))
        for term in ("20 MiB","empty or oversized input","28,935,658","10 kHz","20 kHz",
                     "1575.6","1578.561","8.318791","22.61523","61.07025","1807",
                     "900 次保持","五次原生定义域拒绝","tick3","tick1","拒绝后缺失",
                     "Newton 试迭代及有限差分可在域外评价多项式","不接纳域外物理状态",
                     "5.425258","5.123041","70.63","49.943","70.716","70.71068",
                     "[0.85, 100.005]","未重建或计算","原数据 0 行","硬件验收"):
            self.assertIn(term,out)
        for term in (str(self.pdf),str(self.result),"<img","<svg","base64","<script"):
            self.assertNotIn(term,out)
        parser=PanelParser()
        parser.feed('<article id="frikha">'+out+"</article>")
        self.assertEqual(parser.panels,["frikha"])
        self.assertFalse(parser.active)

    def test_wrong_linked_result(self):
        r=json.loads(self.result.read_bytes())
        r["hardware_acceptance"]=True
        raw=(json.dumps(r,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"wrong.json"
            p.write_bytes(raw)
            with self.assertRaisesRegex(ValueError,"aggregate identity"):
                load_frikha_dq_sampled_projection(p,RESULT_SHA,self.pdf,row())
            with self.assertRaisesRegex(ValueError,"reviewed Frikha sampled result"):
                load_frikha_dq_sampled_projection(p,f.sha(raw),self.pdf,row())
            link=Path(d)/"linked.json"
            link.symlink_to(self.result)
            with self.assertRaises(ValueError):
                load_frikha_dq_sampled_projection(link,RESULT_SHA,self.pdf,row())

    def test_wrong_linked_pdf(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"wrong.pdf"
            p.write_bytes(b"wrong")
            with self.assertRaisesRegex(ValueError,"PDF path/size"):
                load_frikha_dq_sampled_projection(self.result,RESULT_SHA,p,row())
            with p.open("wb") as stream:
                stream.write(b"%PDF-")
                stream.truncate(f.PDF_BYTES)
            with self.assertRaisesRegex(ValueError,"PDF identity"):
                load_frikha_dq_sampled_projection(self.result,RESULT_SHA,p,row())
            link=Path(d)/"linked.pdf"
            link.symlink_to(self.pdf)
            with self.assertRaises(ValueError):
                load_frikha_dq_sampled_projection(self.result,RESULT_SHA,link,row())


if __name__=="__main__":
    unittest.main()

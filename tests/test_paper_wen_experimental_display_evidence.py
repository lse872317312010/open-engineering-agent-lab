import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from test_paper_lc_evidence import PanelParser

from benchmarks import wen_experimental_display as w
from tools.workbench.paper_wen_experimental_display_evidence import (
    DOI,
    ENTRY,
    ENTRY_SHA,
    RESULT_SHA,
    _json,
    load_wen_experimental_display_projection,
    render_local_wen_experimental_display,
)


def row():
    return dict(doi=DOI,input_policy="bundled",intake_cohort="frontier_dec30",
                source_status="source_equations_transcription",
                entrypoint=dict(path=ENTRY,sha256=ENTRY_SHA,module="benchmarks.frontier_wen_rls"))


class WenPanelUnit(unittest.TestCase):
    def test_wrong_identity(self):
        with self.assertRaisesRegex(ValueError,"duplicate"):
            _json(b'{"a":1,"a":2}')
        with self.assertRaisesRegex(ValueError,"reviewed Wen display result"):
            load_wen_experimental_display_projection("missing","0"*64,"missing",row())

    def test_wrong_catalog(self):
        for key,v in (("doi","wrong"),("input_policy","operator_local"),
                      ("intake_cohort","fixed"),("source_status","wrong")):
            r=row()
            r[key]=v
            with self.assertRaisesRegex(ValueError,"catalog identity"):
                load_wen_experimental_display_projection("missing",RESULT_SHA,"missing",r)
        for key,v in (("sha256","0"*64),("path","wrong"),("module","wrong")):
            r=row()
            r["entrypoint"][key]=v
            with self.assertRaisesRegex(ValueError,"existing canonical entrypoint"):
                load_wen_experimental_display_projection("missing",RESULT_SHA,"missing",r)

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
                    w.publish(root/"source",sub/"result.json")
            self.assertFalse(list(old.iterdir()))
            self.assertFalse(list(sub.iterdir()))


@unittest.skipUnless(os.getenv("OEAL_WEN_DISPLAY_RESULT") and os.getenv("OEAL_WEN_DISPLAY_PDF"),
                     "reviewed operator-local PDF/result required")
class WenPanelActual(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.result=Path(os.environ["OEAL_WEN_DISPLAY_RESULT"]).resolve()
        cls.pdf=Path(os.environ["OEAL_WEN_DISPLAY_PDF"]).resolve()

    def load(self):
        return load_wen_experimental_display_projection(self.result,RESULT_SHA,self.pdf,row())

    def test_render(self):
        out=render_local_wen_experimental_display(self.load())
        self.assertEqual(out,render_local_wen_experimental_display(self.load()))
        for term in ("8.21","8.61","0.40 个百分点","114 个可见谐波柱",
                     "3.752746","4.439396","3.822224","显示 RSS 不是完整 THD",
                     "主 ±2 px","宽 ±4 px","原数据 0 行","原始时域采样 RMS",
                     "26.09649","主区间与报告 15% 不相交","宽区间覆盖报告值",
                     "0→10 A","10→0 A","40 ms/div","10 ms/div","0.6644518",
                     "全部三个配对主区间重叠","硬件验收"):
            self.assertIn(term,out)
        for term in (str(self.pdf),str(self.result),"<img","<svg","base64","<script"):
            self.assertNotIn(term,out)
        parser=PanelParser()
        parser.feed('<article id="wen">'+out+"</article>")
        self.assertEqual(parser.panels,["wen"])
        self.assertFalse(parser.active)

    def test_wrong_linked_result(self):
        report=json.loads(self.result.read_bytes())
        report["hardware_acceptance"]=True
        raw=(json.dumps(report,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"wrong.json"
            p.write_bytes(raw)
            with self.assertRaisesRegex(ValueError,"aggregate identity"):
                load_wen_experimental_display_projection(p,RESULT_SHA,self.pdf,row())
            with self.assertRaisesRegex(ValueError,"reviewed Wen display result"):
                load_wen_experimental_display_projection(p,w.sha(raw),self.pdf,row())
            link=Path(d)/"linked.json"
            link.symlink_to(self.result)
            with self.assertRaises(ValueError):
                load_wen_experimental_display_projection(link,RESULT_SHA,self.pdf,row())

    def test_wrong_linked_pdf(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"wrong.pdf"
            p.write_bytes(b"wrong")
            with self.assertRaisesRegex(ValueError,"PDF path/size"):
                load_wen_experimental_display_projection(self.result,RESULT_SHA,p,row())
            with p.open("wb") as f:
                f.write(b"%PDF-")
                f.truncate(w.SOURCE_BYTES)
            with self.assertRaisesRegex(ValueError,"PDF identity"):
                load_wen_experimental_display_projection(self.result,RESULT_SHA,p,row())
            link=Path(d)/"linked.pdf"
            link.symlink_to(self.pdf)
            with self.assertRaises(ValueError):
                load_wen_experimental_display_projection(self.result,RESULT_SHA,link,row())


if __name__=="__main__":
    unittest.main()

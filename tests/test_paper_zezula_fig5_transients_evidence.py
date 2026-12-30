import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from test_paper_lc_evidence import PanelParser

from benchmarks import zezula_fig5_transients as z
from tools.workbench.paper_zezula_fig5_transients_evidence import (
    DOI,
    ENTRY,
    ENTRY_SHA,
    RESULT_SHA,
    _json,
    load_zezula_fig5_transients_projection,
    render_local_zezula_fig5_transients,
)


def row():
    return dict(doi=DOI,input_policy="operator_local",intake_cohort="frontier_dec30",
                entrypoint=dict(path=ENTRY,sha256=ENTRY_SHA,
                                module="benchmarks.frontier_zezula_isc_dtm"))


class Fig5PanelUnit(unittest.TestCase):
    def test_wrong_identity(self):
        with self.assertRaisesRegex(ValueError,"duplicate"):
            _json(b'{"a":1,"a":2}')
        with self.assertRaisesRegex(ValueError,"reviewed Zezula Fig5 result"):
            load_zezula_fig5_transients_projection("missing","0"*64,"missing",row())

    def test_wrong_catalog(self):
        for key,v in (("doi","wrong"),("input_policy","bundled"),("intake_cohort","fixed")):
            r=row()
            r[key]=v
            with self.assertRaisesRegex(ValueError,"catalog identity"):
                load_zezula_fig5_transients_projection("missing",RESULT_SHA,"missing",r)
        for key,v in (("sha256","0"*64),("path","wrong"),("module","wrong")):
            r=row()
            r["entrypoint"][key]=v
            with self.assertRaisesRegex(ValueError,"existing canonical entrypoint"):
                load_zezula_fig5_transients_projection("missing",RESULT_SHA,"missing",r)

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

            with patch.object(z,"run",side_effect=change):
                with self.assertRaisesRegex(ValueError,"parent changed"):
                    z.publish(root/"source",sub/"result.json")
            self.assertFalse(list(old.iterdir()))
            self.assertFalse(list(sub.iterdir()))


@unittest.skipUnless(os.getenv("OEAL_ZEZULA_FIG5_RESULT") and os.getenv("OEAL_ZEZULA_FIG5_PDF"),
                     "reviewed operator-local PDF/result required")
class Fig5PanelActual(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.result=Path(os.environ["OEAL_ZEZULA_FIG5_RESULT"]).resolve()
        cls.pdf=Path(os.environ["OEAL_ZEZULA_FIG5_PDF"]).resolve()

    def load(self):
        return load_zezula_fig5_transients_projection(self.result,RESULT_SHA,self.pdf,row())

    def test_render(self):
        out=render_local_zezula_fig5_transients(self.load())
        self.assertEqual(out,render_local_zezula_fig5_transients(self.load()))
        for term in ("HTTP 429","3d9bd083","24480139","123075628","144103798",
                     "原数据 0 行","滤波后处理计算的电磁转矩","实际转速或电压信号",
                     "25 条矢量路径","32 个重叠窗口","99%","不填补缺段",
                     "1.25 pt","宽 ±2 pt","16/32","14/32","0.5392693",
                     "0.1251896","0.3234409","1.379371","[0.0, 20.0]",
                     "不足以验证因果","无原始 ADC","硬件验收"):
            self.assertIn(term,out)
        for term in (str(self.pdf),str(self.result),"<img","<svg","base64","<script"):
            self.assertNotIn(term,out)
        parser=PanelParser()
        parser.feed('<article id="fig5">'+out+"</article>")
        self.assertEqual(parser.panels,["fig5"])
        self.assertFalse(parser.active)

    def test_wrong_linked_result(self):
        report=json.loads(self.result.read_bytes())
        report["hardware_acceptance"]=True
        raw=(json.dumps(report,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"wrong.json"
            p.write_bytes(raw)
            with self.assertRaisesRegex(ValueError,"aggregate identity"):
                load_zezula_fig5_transients_projection(p,RESULT_SHA,self.pdf,row())
            with self.assertRaisesRegex(ValueError,"reviewed Zezula Fig5 result"):
                load_zezula_fig5_transients_projection(p,z.sha(raw),self.pdf,row())
            link=Path(d)/"linked.json"
            link.symlink_to(self.result)
            with self.assertRaises(ValueError):
                load_zezula_fig5_transients_projection(link,RESULT_SHA,self.pdf,row())

    def test_wrong_linked_pdf(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"wrong.pdf"
            p.write_bytes(b"wrong")
            with self.assertRaisesRegex(ValueError,"PDF path/size"):
                load_zezula_fig5_transients_projection(self.result,RESULT_SHA,p,row())
            with p.open("wb") as f:
                f.write(b"%PDF-")
                f.truncate(z.SOURCE_BYTES)
            with self.assertRaisesRegex(ValueError,"PDF identity"):
                load_zezula_fig5_transients_projection(self.result,RESULT_SHA,p,row())
            link=Path(d)/"linked.pdf"
            link.symlink_to(self.pdf)
            with self.assertRaises(ValueError):
                load_zezula_fig5_transients_projection(self.result,RESULT_SHA,link,row())


if __name__=="__main__":
    unittest.main()

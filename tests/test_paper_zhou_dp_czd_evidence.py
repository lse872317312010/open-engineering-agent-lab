import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from test_paper_lc_evidence import PanelParser

from benchmarks import frontier_zhou_dp_czd as z
from tools.workbench.paper_zhou_dp_czd_evidence import (
    CODE_SHA,
    DOI,
    ENTRY,
    RESULT_SHA,
    _json,
    load_zhou_dp_czd_projection,
    render_local_zhou_dp_czd,
)


def row():
    return dict(doi=DOI,input_policy="operator_local",intake_cohort="frontier_dec30",
                entrypoint=dict(path=ENTRY,sha256=CODE_SHA,module="benchmarks.frontier_zhou_dp_czd"))


class ZhouPanelUnit(unittest.TestCase):
    def test_wrong_identity(self):
        with self.assertRaisesRegex(ValueError,"duplicate"):
            _json(b'{"a":1,"a":2}')
        with self.assertRaisesRegex(ValueError,"reviewed Zhou CZD result"):
            load_zhou_dp_czd_projection("missing","0"*64,"missing",row())

    def test_generator_page_key_order(self):
        report=dict(source=dict(source_page_sha256=z.PAGE_PINS,render_sha256=z.RENDER_PINS))
        raw=(json.dumps(report,sort_keys=True,indent=2)+"\n").encode()
        decoded=_json(raw)
        self.assertEqual(decoded["source"]["source_page_sha256"],
                         {str(n):v for n,v in z.PAGE_PINS.items()})
        reordered=(json.dumps(decoded,sort_keys=True,indent=2)+"\n").encode()
        self.assertNotEqual(reordered,raw)
        with self.assertRaisesRegex(ValueError,"noncanonical"):
            _json(reordered)

    def test_wrong_catalog(self):
        for key,v in (("doi","wrong"),("input_policy","bundled"),("intake_cohort","fixed")):
            r=row()
            r[key]=v
            with self.assertRaisesRegex(ValueError,"catalog identity"):
                load_zhou_dp_czd_projection("missing",RESULT_SHA,"missing",r)
        for key,v in (("sha256","0"*64),("path","wrong"),("module","wrong")):
            r=row()
            r["entrypoint"][key]=v
            with self.assertRaisesRegex(ValueError,"canonical entrypoint"):
                load_zhou_dp_czd_projection("missing",RESULT_SHA,"missing",r)

    def test_output_parent_race(self):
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


@unittest.skipUnless(os.getenv("OEAL_ZHOU_CZD_RESULT") and os.getenv("OEAL_ZHOU_CZD_PDF"),
                     "reviewed operator-local result and exact source required")
class ZhouPanelActual(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.result=Path(os.environ["OEAL_ZHOU_CZD_RESULT"]).resolve()
        cls.pdf=Path(os.environ["OEAL_ZHOU_CZD_PDF"]).resolve()

    def load(self):
        return load_zhou_dp_czd_projection(self.result,RESULT_SHA,self.pdf,row())

    def test_render(self):
        out=render_local_zhou_dp_czd(self.load())
        self.assertEqual(out,render_local_zhou_dp_czd(self.load()))
        for term in ("Fig12","THD %","3.72","2.02","3.32","2.07","0.5484","0.06049",
                     "0.54/0.17%","1.724798","0.004187115","-1375.995","1.723015",
                     "36,000","288,000","0.05/0.1/0.2 A","12/14/18","DP_oracle_voltage",
                     "非可部署条件","0.1975787","0.1979316","DP 未优于 DM",
                     "原作者实际替换阈值未知","原作者完整闭环、源论文 THD 复现",
                     "本项目硬件/科学验收"):
            self.assertIn(term,out)
        for term in (str(self.pdf),str(self.result),"<img","<svg","base64","<script"):
            self.assertNotIn(term,out)
        parser=PanelParser()
        parser.feed('<article id="zhou">'+out+"</article>")
        self.assertEqual(parser.panels,["zhou"])
        self.assertFalse(parser.active)

    def test_wrong_linked_result(self):
        report=json.loads(self.result.read_bytes())
        report["hardware_acceptance"]=True
        raw=(json.dumps(report,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"wrong.json"
            p.write_bytes(raw)
            with self.assertRaisesRegex(ValueError,"aggregate identity"):
                load_zhou_dp_czd_projection(p,RESULT_SHA,self.pdf,row())
            with self.assertRaisesRegex(ValueError,"reviewed Zhou CZD result"):
                load_zhou_dp_czd_projection(p,z.sha(raw),self.pdf,row())
            link=Path(d)/"linked.json"
            link.symlink_to(self.result)
            with self.assertRaises(ValueError):
                load_zhou_dp_czd_projection(link,RESULT_SHA,self.pdf,row())

    def test_wrong_linked_pdf(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"wrong.pdf"
            p.write_bytes(b"wrong")
            with self.assertRaisesRegex(ValueError,"PDF path/size"):
                load_zhou_dp_czd_projection(self.result,RESULT_SHA,p,row())
            with p.open("wb") as f:
                f.write(b"%PDF-")
                f.truncate(z.PDF_BYTES)
            with self.assertRaisesRegex(ValueError,"PDF identity"):
                load_zhou_dp_czd_projection(self.result,RESULT_SHA,p,row())
            link=Path(d)/"linked.pdf"
            link.symlink_to(self.pdf)
            with self.assertRaises(ValueError):
                load_zhou_dp_czd_projection(self.result,RESULT_SHA,link,row())


if __name__=="__main__":
    unittest.main()

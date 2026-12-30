import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from test_paper_lc_evidence import PanelParser

from benchmarks import frontier_kovbasa_gan_deadtime as k
from tools.workbench.paper_kovbasa_gan_evidence import (
    CODE_SHA,
    DOI,
    ENTRY,
    RESULT_SHA,
    _json,
    load_kovbasa_gan_projection,
    render_local_kovbasa_gan,
)


def row():
    return dict(doi=DOI,input_policy="operator_local",intake_cohort="frontier_dec30",
                entrypoint=dict(path=ENTRY,sha256=CODE_SHA,
                                module="benchmarks.frontier_kovbasa_gan_deadtime"))


class KovPanelUnit(unittest.TestCase):
    def test_wrong_identity(self):
        with self.assertRaisesRegex(ValueError,"duplicate"):
            _json(b'{"a":1,"a":2}')
        with self.assertRaisesRegex(ValueError,"reviewed Kovbasa result"):
            load_kovbasa_gan_projection("missing","0"*64,"missing",row())

    def test_wrong_catalog(self):
        for key,value in (("doi","wrong"),("input_policy","bundled"),("intake_cohort","fixed")):
            r=row()
            r[key]=value
            with self.assertRaisesRegex(ValueError,"catalog identity"):
                load_kovbasa_gan_projection("missing",RESULT_SHA,"missing",r)
        for key,value in (("sha256","0"*64),("path","wrong"),("module","wrong")):
            r=row()
            r["entrypoint"][key]=value
            with self.assertRaisesRegex(ValueError,"canonical entrypoint"):
                load_kovbasa_gan_projection("missing",RESULT_SHA,"missing",r)

    def test_parent_change_guard(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d).resolve()
            sub=root/"sub"
            sub.mkdir()
            old=root/"old"

            def race(_):
                sub.rename(old)
                sub.mkdir()
                return {"v":1}

            with patch.object(k,"run",side_effect=race):
                with self.assertRaisesRegex(ValueError,"parent changed"):
                    k.publish(root/"source",sub/"result.json")
            self.assertFalse(list(old.iterdir()))
            self.assertFalse(list(sub.iterdir()))


@unittest.skipUnless(os.getenv("OEAL_KOVBASA_GAN_RESULT") and os.getenv("OEAL_KOVBASA_GAN_PDF"),
                     "reviewed operator-local result and exact PDF required")
class KovPanelActual(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.result=Path(os.environ["OEAL_KOVBASA_GAN_RESULT"]).resolve()
        cls.pdf=Path(os.environ["OEAL_KOVBASA_GAN_PDF"]).resolve()

    def load(self):
        return load_kovbasa_gan_projection(self.result,RESULT_SHA,self.pdf,row())

    def test_render(self):
        out=render_local_kovbasa_gan(self.load())
        self.assertEqual(out,render_local_kovbasa_gan(self.load()))
        for term in ("感应电机（非 PMSM）","Ri","未单列每个统计值","明确实验统计",
                     "2.5 V","4.4 V/µs","0.2426245","0.2886896","0.4905439",
                     "0.02533114","0.8493658","3.076","37.94466","10.59818",
                     "162","4.831535","84","60,480","同步理想符号","跨零置零","上一拍采样",
                     "26.4","3.762579","1.347219","0.44","PMSM 硬件外推",
                     "未补","原始独立实测电压"):
            self.assertIn(term,out)
        for term in (str(self.pdf),str(self.result),"<img","<svg","base64","<script"):
            self.assertNotIn(term,out)
        parser=PanelParser()
        parser.feed('<article id="kov">'+out+"</article>")
        self.assertEqual(parser.panels,["kov"])
        self.assertFalse(parser.active)

    def test_wrong_linked_result(self):
        report=json.loads(self.result.read_bytes())
        report["hardware_acceptance"]=True
        raw=(json.dumps(report,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"wrong.json"
            p.write_bytes(raw)
            with self.assertRaisesRegex(ValueError,"aggregate identity"):
                load_kovbasa_gan_projection(p,RESULT_SHA,self.pdf,row())
            with self.assertRaisesRegex(ValueError,"reviewed Kovbasa result"):
                load_kovbasa_gan_projection(p,k.sha(raw),self.pdf,row())
            link=Path(d)/"linked.json"
            link.symlink_to(self.result)
            with self.assertRaises(ValueError):
                load_kovbasa_gan_projection(link,RESULT_SHA,self.pdf,row())

    def test_wrong_linked_pdf(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"wrong.pdf"
            p.write_bytes(b"wrong")
            with self.assertRaisesRegex(ValueError,"PDF path/size"):
                load_kovbasa_gan_projection(self.result,RESULT_SHA,p,row())
            with p.open("wb") as f:
                f.write(b"%PDF-")
                f.truncate(k.PDF_BYTES)
            with self.assertRaisesRegex(ValueError,"PDF identity"):
                load_kovbasa_gan_projection(self.result,RESULT_SHA,p,row())
            link=Path(d)/"linked.pdf"
            link.symlink_to(self.pdf)
            with self.assertRaises(ValueError):
                load_kovbasa_gan_projection(self.result,RESULT_SHA,link,row())


if __name__=="__main__":
    unittest.main()

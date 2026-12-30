import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from test_paper_lc_evidence import PanelParser

from benchmarks import frontier_yu_lns_dpcc as y
from tools.workbench.paper_yu_lns_dpcc_evidence import (
    CODE_SHA,
    DOI,
    ENTRY,
    RESULT_SHA,
    _json,
    load_yu_lns_dpcc_projection,
    render_local_yu_lns_dpcc,
)


def row():
    return dict(doi=DOI,input_policy="operator_local",intake_cohort="frontier_dec30",
                entrypoint=dict(path=ENTRY,sha256=CODE_SHA,module="benchmarks.frontier_yu_lns_dpcc"))


class YuPanelUnit(unittest.TestCase):
    def test_wrong_identity(self):
        with self.assertRaisesRegex(ValueError,"duplicate"):
            _json(b'{"a":1,"a":2}')
        with self.assertRaisesRegex(ValueError,"reviewed Yu result"):
            load_yu_lns_dpcc_projection("missing","0"*64,"missing",row())

    def test_wrong_catalog(self):
        for k,v in (("doi","wrong"),("input_policy","bundled"),("intake_cohort","fixed")):
            r=row()
            r[k]=v
            with self.assertRaisesRegex(ValueError,"catalog identity"):
                load_yu_lns_dpcc_projection("missing",RESULT_SHA,"missing",r)
        for k,v in (("sha256","0"*64),("path","wrong"),("module","wrong")):
            r=row()
            r["entrypoint"][k]=v
            with self.assertRaisesRegex(ValueError,"canonical entrypoint"):
                load_yu_lns_dpcc_projection("missing",RESULT_SHA,"missing",r)

    def test_publication_late_race(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d).resolve()
            destination=root/"result.json"
            src=root/"source"
            src.write_bytes(b"source")
            alias=root/"alias"
            os.link(src,alias)
            with patch.object(y,"run",return_value={"v":1}) as run:
                with self.assertRaises(FileExistsError):
                    y.publish(src,alias)
                run.assert_not_called()
                real_link=os.link

                def race(a,b,**kw):
                    destination.symlink_to(root/"missing")
                    return real_link(a,b,**kw)

                with patch.object(y.os,"link",side_effect=race):
                    with self.assertRaises(FileExistsError):
                        y.publish(src,destination)
                self.assertTrue(destination.is_symlink())
                self.assertFalse(list(root.glob(".yu-stage-*")))
                self.assertEqual(src.read_bytes(),b"source")
                destination.unlink()
                with patch.object(y,"run",side_effect=ValueError("failure")):
                    with self.assertRaises(ValueError):
                        y.publish(src,destination)
                self.assertFalse(destination.exists())
            sub=root/"sub"
            sub.mkdir()
            old=root/"old"

            def change(_):
                sub.rename(old)
                sub.mkdir()
                return {"v":1}

            with patch.object(y,"run",side_effect=change):
                with self.assertRaisesRegex(ValueError,"parent changed"):
                    y.publish(src,sub/"result.json")
            self.assertFalse(list(old.iterdir()))
            self.assertFalse(list(sub.iterdir()))


@unittest.skipUnless(os.getenv("OEAL_YU_LNS_RESULT") and os.getenv("OEAL_YU_LNS_PDF"),
                     "reviewed operator-local exact PDF and result required")
class YuPanelActual(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.result=Path(os.environ["OEAL_YU_LNS_RESULT"]).resolve()
        cls.pdf=Path(os.environ["OEAL_YU_LNS_PDF"]).resolve()

    def load(self):
        return load_yu_lns_dpcc_projection(self.result,RESULT_SHA,self.pdf,row())

    def test_render(self):
        out=render_local_yu_lns_dpcc(self.load())
        self.assertEqual(out,render_local_yu_lns_dpcc(self.load()))
        for term in ("29,005,427","20 MiB","6 kHz","1 kHz","1.02 pp","1.03 pp","THD (%)",
                     "13.27","12.15","相对降幅","1.570796","-548.7207","-280","0.2222222",
                     "18,000","144,000","2/30","1.634386","3.169836","5.062785","9.069587",
                     "0.8084756","1.499254","200 V","30 A","前一拍持有",
                     "不证明作者代码错误或不稳定","本项目硬件或科学验收"):
            self.assertIn(term,out)
        for term in (str(self.pdf),str(self.result),"<img","<svg","base64","<script"):
            self.assertNotIn(term,out)
        parser=PanelParser()
        parser.feed('<article id="yu">'+out+"</article>")
        self.assertEqual(parser.panels,["yu"])
        self.assertFalse(parser.active)

    def test_wrong_linked_result(self):
        report=json.loads(self.result.read_bytes())
        report["hardware_acceptance"]=True
        raw=(json.dumps(report,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"wrong.json"
            p.write_bytes(raw)
            with self.assertRaisesRegex(ValueError,"aggregate identity"):
                load_yu_lns_dpcc_projection(p,RESULT_SHA,self.pdf,row())
            with self.assertRaisesRegex(ValueError,"reviewed Yu result"):
                load_yu_lns_dpcc_projection(p,y.digest(raw),self.pdf,row())
            link=Path(d)/"linked.json"
            link.symlink_to(self.result)
            with self.assertRaises(ValueError):
                load_yu_lns_dpcc_projection(link,RESULT_SHA,self.pdf,row())

    def test_wrong_linked_pdf(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"wrong.pdf"
            p.write_bytes(b"wrong")
            with self.assertRaisesRegex(ValueError,"PDF path/size"):
                load_yu_lns_dpcc_projection(self.result,RESULT_SHA,p,row())
            with p.open("wb") as f:
                f.write(b"%PDF-")
                f.truncate(y.PDF_BYTES)
            with self.assertRaisesRegex(ValueError,"PDF identity"):
                load_yu_lns_dpcc_projection(self.result,RESULT_SHA,p,row())
            link=Path(d)/"linked.pdf"
            link.symlink_to(self.pdf)
            with self.assertRaises(ValueError):
                load_yu_lns_dpcc_projection(self.result,RESULT_SHA,link,row())


if __name__=="__main__":
    unittest.main()

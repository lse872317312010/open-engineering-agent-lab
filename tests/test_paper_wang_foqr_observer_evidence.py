import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from test_paper_lc_evidence import PanelParser

from benchmarks import wang_foqr_observer as w
from tools.workbench.paper_wang_foqr_observer_evidence import (
    DOI,
    ENTRY,
    ENTRY_SHA,
    RESULT_SHA,
    _json,
    load_wang_foqr_observer_projection,
    render_local_wang_foqr_observer,
)


def row():
    return dict(doi=DOI,input_policy="operator_local",
                source_status="publisher_text_and_data_required",
                intake_cohort="frontier_dec30",
                entrypoint=dict(path=ENTRY,sha256=ENTRY_SHA,module="benchmarks.frontier_wang_foqr"))


class FoqrPanelUnit(unittest.TestCase):
    def test_wrong_identity(self):
        with self.assertRaisesRegex(ValueError,"duplicate"):
            _json(b'{"a":1,"a":2}')
        with self.assertRaisesRegex(ValueError,"reviewed FOQR observer result"):
            load_wang_foqr_observer_projection("missing","0"*64,"missing",row())

    def test_wrong_catalog_and_core(self):
        for key,v in (("doi","wrong"),("input_policy","bundled"),
                      ("source_status","wrong"),("intake_cohort","fixed")):
            r=row()
            r[key]=v
            with self.assertRaisesRegex(ValueError,"catalog identity"):
                load_wang_foqr_observer_projection("missing",RESULT_SHA,"missing",r)
        for key,v in (("sha256","0"*64),("path","wrong"),("module","wrong")):
            r=row()
            r["entrypoint"][key]=v
            with self.assertRaisesRegex(ValueError,"canonical entrypoint"):
                load_wang_foqr_observer_projection("missing",RESULT_SHA,"missing",r)
        with patch.dict(w.CORE,{"src/oeal/transforms.py":"0"*64}):
            with self.assertRaisesRegex(ValueError,"core identity"):
                load_wang_foqr_observer_projection("missing",RESULT_SHA,"missing",row())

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


@unittest.skipUnless(os.getenv("OEAL_FOQR_OBSERVER_RESULT") and os.getenv("OEAL_FOQR_OBSERVER_PDF"),
                     "reviewed operator-local PDF/result required")
class FoqrPanelActual(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.result=Path(os.environ["OEAL_FOQR_OBSERVER_RESULT"]).resolve()
        cls.pdf=Path(os.environ["OEAL_FOQR_OBSERVER_PDF"]).resolve()

    def load(self):
        return load_wang_foqr_observer_projection(self.result,RESULT_SHA,self.pdf,row())

    def test_render(self):
        out=render_local_wang_foqr_observer(self.load())
        self.assertEqual(out,render_local_wang_foqr_observer(self.load()))
        for term in ("20 MiB","22,402,669","empty or oversized input","16 kHz",
                     "未给定精确 wc","32.31307","314.8247","10.468","24.135",
                     "17.84983","17.80280","22.03644","18°","1.03573","1.000711",
                     "21 条条件中 12 条","9 条条件","9600","28800",
                     "0.3962759","0.01629631","0.1227354","不是实际作者固件不稳定",
                     "固定已知预估角偏差 +10°","原数据 0 行","硬件验收"):
            self.assertIn(term,out)
        for term in (str(self.pdf),str(self.result),"<img","<svg","base64","<script"):
            self.assertNotIn(term,out)
        parser=PanelParser()
        parser.feed('<article id="foqr">'+out+"</article>")
        self.assertEqual(parser.panels,["foqr"])
        self.assertFalse(parser.active)

    def test_wrong_linked_result(self):
        r=json.loads(self.result.read_bytes())
        r["hardware_acceptance"]=True
        raw=(json.dumps(r,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"wrong.json"
            p.write_bytes(raw)
            with self.assertRaisesRegex(ValueError,"aggregate identity"):
                load_wang_foqr_observer_projection(p,RESULT_SHA,self.pdf,row())
            with self.assertRaisesRegex(ValueError,"reviewed FOQR observer result"):
                load_wang_foqr_observer_projection(p,w.sha(raw),self.pdf,row())
            link=Path(d)/"linked.json"
            link.symlink_to(self.result)
            with self.assertRaises(ValueError):
                load_wang_foqr_observer_projection(link,RESULT_SHA,self.pdf,row())

    def test_wrong_linked_pdf(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"wrong.pdf"
            p.write_bytes(b"wrong")
            with self.assertRaisesRegex(ValueError,"PDF path/size"):
                load_wang_foqr_observer_projection(self.result,RESULT_SHA,p,row())
            with p.open("wb") as stream:
                stream.write(b"%PDF-")
                stream.truncate(w.PDF_BYTES)
            with self.assertRaisesRegex(ValueError,"PDF identity"):
                load_wang_foqr_observer_projection(self.result,RESULT_SHA,p,row())
            link=Path(d)/"linked.pdf"
            link.symlink_to(self.pdf)
            with self.assertRaises(ValueError):
                load_wang_foqr_observer_projection(self.result,RESULT_SHA,link,row())


if __name__=="__main__":
    unittest.main()

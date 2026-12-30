import json
import os
import tempfile
import unittest
from pathlib import Path

from test_paper_lc_evidence import PanelParser

from benchmarks import frontier_sun_presync as s
from tools.workbench.paper_sun_presync_evidence import (
    CODE_SHA,
    DOI,
    ENTRY,
    RESULT_SHA,
    _json,
    load_sun_presync_projection,
    render_local_sun_presync,
)


def row():
    return dict(doi=DOI,input_policy="operator_local",intake_cohort="frontier_dec30",
                entrypoint=dict(path=ENTRY,sha256=CODE_SHA))


class SunPanelUnit(unittest.TestCase):
    def test_duplicate_and_hash(self):
        with self.assertRaisesRegex(ValueError,"duplicate"):
            _json(b'{"a":1,"a":2}')
        with self.assertRaisesRegex(ValueError,"reviewed Sun presync result identity"):
            load_sun_presync_projection("missing","0"*64,"missing",row())

    def test_wrong_catalog(self):
        for key,value in (("doi","wrong"),("input_policy","bundled")):
            r=row()
            r[key]=value
            with self.assertRaisesRegex(ValueError,"catalog"):
                load_sun_presync_projection("missing",RESULT_SHA,"missing",r)
        r=row()
        r["entrypoint"]["sha256"]="0"*64
        with self.assertRaisesRegex(ValueError,"entrypoint bytes"):
            load_sun_presync_projection("missing",RESULT_SHA,"missing",r)


@unittest.skipUnless(os.getenv("OEAL_SUN_PRESYNC_RESULT") and os.getenv("OEAL_SUN_PRESYNC_PDF"),
                     "reviewed operator-local result and PDF required")
class SunPanelActual(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.result=Path(os.environ["OEAL_SUN_PRESYNC_RESULT"]).resolve()
        cls.pdf=Path(os.environ["OEAL_SUN_PRESYNC_PDF"]).resolve()

    def load(self):
        return load_sun_presync_projection(self.result,RESULT_SHA,self.pdf,row())

    def test_render(self):
        out=render_local_sun_presync(self.load())
        self.assertEqual(out,render_local_sun_presync(self.load()))
        for term in (
            "13.8857","19.5882","3.04412","2.6087","6.46154","6.66667","10.7692",
            "0.00872654","-0.00112304","-0.042232","6400","1600","0.592389",
            "140.876","2.99972","0.577867","0.54°","6.0648","0.038601",
            "不能声称旧一拍总是更差","非作者增益换算","不宣称原作者完整控制器、科学或独立硬件验证",
        ):
            self.assertIn(term,out)
        self.assertIn("0.577867° &lt; 0.592389°",out)
        self.assertNotIn(str(self.pdf),out)
        self.assertNotIn(str(self.result),out)
        self.assertNotIn("<img",out)
        self.assertNotIn("<svg",out)
        self.assertNotIn("base64",out)
        parser=PanelParser()
        parser.feed('<article id="sun">'+out+"</article>")
        self.assertEqual(parser.panels,["sun"])
        self.assertFalse(parser.active)

    def test_resealed_linked_result(self):
        d=json.loads(self.result.read_bytes())
        d["hardware_acceptance"]=True
        raw=(json.dumps(d,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/"wrong.json"
            p.write_bytes(raw)
            with self.assertRaisesRegex(ValueError,"aggregate result identity"):
                load_sun_presync_projection(p,RESULT_SHA,self.pdf,row())
            with self.assertRaisesRegex(ValueError,"reviewed Sun presync result identity"):
                load_sun_presync_projection(p,s.sha(raw),self.pdf,row())
            p=Path(tmp)/"linked.json"
            p.symlink_to(self.result)
            with self.assertRaises(ValueError):
                load_sun_presync_projection(p,RESULT_SHA,self.pdf,row())

    def test_wrong_and_linked_pdf(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/"wrong.pdf"
            p.write_bytes(b"wrong")
            with self.assertRaisesRegex(ValueError,"wrong exact Sun"):
                load_sun_presync_projection(self.result,RESULT_SHA,p,row())
            with p.open("wb") as f:
                f.truncate(s.PDF_BYTES)
            with self.assertRaisesRegex(ValueError,"wrong exact Sun presync PDF identity"):
                load_sun_presync_projection(self.result,RESULT_SHA,p,row())
            p=Path(tmp)/"linked.pdf"
            p.symlink_to(self.pdf)
            with self.assertRaises(ValueError):
                load_sun_presync_projection(self.result,RESULT_SHA,p,row())

import json
import os
import tempfile
import unittest
from pathlib import Path

from test_paper_lc_evidence import PanelParser

from benchmarks import frontier_cui_harmonics as c
from tools.workbench.paper_cui_harmonics_evidence import (
    CODE_SHA,
    DOI,
    ENTRY,
    RESULT_SHA,
    _json,
    load_cui_harmonics_projection,
    render_local_cui_harmonics,
)


def row():
    return dict(doi=DOI,input_policy="operator_local",intake_cohort="frontier_dec30",
                entrypoint=dict(path=ENTRY,sha256=CODE_SHA))


class CuiPanelUnit(unittest.TestCase):
    def test_hash_duplicate_json(self):
        with self.assertRaisesRegex(ValueError,"duplicate"):
            _json(b'{"a":1,"a":2}')
        with self.assertRaisesRegex(ValueError,"reviewed Cui result identity"):
            load_cui_harmonics_projection("missing","0"*64,"missing",row())

    def test_wrong_catalog(self):
        for key,value in (("doi","wrong"),("input_policy","bundled")):
            r=row()
            r[key]=value
            with self.assertRaisesRegex(ValueError,"catalog"):
                load_cui_harmonics_projection("missing",RESULT_SHA,"missing",r)
        r=row()
        r["entrypoint"]["sha256"]="0"*64
        with self.assertRaisesRegex(ValueError,"entrypoint bytes"):
            load_cui_harmonics_projection("missing",RESULT_SHA,"missing",r)


@unittest.skipUnless(os.getenv("OEAL_CUI_RESULT") and os.getenv("OEAL_CUI_PDF"),
                     "reviewed operator-local result and PDF")
class CuiPanelActual(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.result=Path(os.environ["OEAL_CUI_RESULT"]).resolve()
        cls.pdf=Path(os.environ["OEAL_CUI_PDF"]).resolve()

    def load(self):
        return load_cui_harmonics_projection(self.result,RESULT_SHA,self.pdf,row())

    def test_render(self):
        out=render_local_cui_harmonics(self.load())
        self.assertEqual(out,render_local_cui_harmonics(self.load()))
        for term in (
            "CC BY 4.0","2.0026","16.0832","0.0958231","0.104013","952.1",
            "968.104","197.25","61个整数秒","6.85976e-10","140 Hz","38.3267%",
            "37.1926%","0.408843","0.201212","14400","0.00346908","6.68851",
            "3.7254","0.475472","不宣称独立硬件验证",
        ):
            self.assertIn(term,out)
        self.assertNotIn(str(self.pdf),out)
        self.assertNotIn(str(self.result),out)
        self.assertNotIn("<img",out)
        self.assertNotIn("<svg",out)
        self.assertNotIn("base64",out)
        parser=PanelParser()
        parser.feed('<article id="cui">'+out+"</article>")
        self.assertEqual(parser.panels,["cui"])
        self.assertFalse(parser.active)

    def test_resealed_and_linked(self):
        data=json.loads(self.result.read_bytes())
        data["hardware_acceptance"]=True
        raw=(json.dumps(data,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"wrong.json"
            p.write_bytes(raw)
            with self.assertRaisesRegex(ValueError,"aggregate result identity"):
                load_cui_harmonics_projection(p,RESULT_SHA,self.pdf,row())
            with self.assertRaisesRegex(ValueError,"reviewed Cui result identity"):
                load_cui_harmonics_projection(p,c.sha(raw),self.pdf,row())
            p=Path(d)/"linked.json"
            p.symlink_to(self.result)
            with self.assertRaises(ValueError):
                load_cui_harmonics_projection(p,RESULT_SHA,self.pdf,row())

    def test_wrong_pdf(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"wrong.pdf"
            p.write_bytes(b"wrong")
            with self.assertRaisesRegex(ValueError,"wrong exact Cui"):
                load_cui_harmonics_projection(self.result,RESULT_SHA,p,row())
            p=Path(d)/"linked.pdf"
            p.symlink_to(self.pdf)
            with self.assertRaises(ValueError):
                load_cui_harmonics_projection(self.result,RESULT_SHA,p,row())

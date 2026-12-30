import json
import os
import tempfile
import unittest
from pathlib import Path

from test_paper_lc_evidence import PanelParser

from benchmarks import frontier_ortatepe_srls as s
from tools.workbench.paper_ortatepe_srls_evidence import (
    CODE_SHA,
    DOI,
    ENTRY,
    RESULT_SHA,
    _json,
    load_ortatepe_srls_projection,
    render_local_ortatepe_srls,
)


def row():
    return dict(doi=DOI,input_policy="operator_local",intake_cohort="frontier_dec30",
                entrypoint=dict(path=ENTRY,sha256=CODE_SHA,module="benchmarks.frontier_ortatepe_srls"))


class SRLSPanelUnit(unittest.TestCase):
    def test_wrong_identity(self):
        with self.assertRaisesRegex(ValueError,"duplicate"):
            _json(b'{"a":1,"a":2}')
        with self.assertRaisesRegex(ValueError,"reviewed SRLS result"):
            load_ortatepe_srls_projection("missing","0"*64,"missing",row())

    def test_wrong_catalog(self):
        for k,v in (("doi","wrong"),("input_policy","bundled"),("intake_cohort","fixed")):
            r=row()
            r[k]=v
            with self.assertRaisesRegex(ValueError,"catalog identity"):
                load_ortatepe_srls_projection("missing",RESULT_SHA,"missing",r)
        for k,v in (("sha256","0"*64),("path","wrong"),("module","wrong")):
            r=row()
            r["entrypoint"][k]=v
            with self.assertRaisesRegex(ValueError,"catalog entrypoint"):
                load_ortatepe_srls_projection("missing",RESULT_SHA,"missing",r)


@unittest.skipUnless(os.getenv("OEAL_ORTATEPE_SRLS_RESULT") and os.getenv("OEAL_ORTATEPE_SRLS_PDF"),
                     "reviewed operator-local PDF and result required")
class SRLSPanelActual(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.result=Path(os.environ["OEAL_ORTATEPE_SRLS_RESULT"]).resolve()
        cls.pdf=Path(os.environ["OEAL_ORTATEPE_SRLS_PDF"]).resolve()

    def load(self):
        return load_ortatepe_srls_projection(self.result,RESULT_SHA,self.pdf,row())

    def test_render(self):
        out=render_local_ortatepe_srls(self.load())
        self.assertEqual(out,render_local_ortatepe_srls(self.load()))
        for term in ("14.4","26.5","28.8","53%","22.58596","32.98672",
                     "12000","48000","54组","39组","36组","15组","0.0002089178",
                     "literal_d","voltage_q","oracle_nuisance","filtered_interval_aligned",
                     "首个拒绝估计","不等于作者系统不稳定","无原作者完整实验、科学或独立硬件验收"):
            self.assertIn(term,out)
        for x in (str(self.pdf),str(self.result),"<img","<svg","base64"):
            self.assertNotIn(x,out)
        parser=PanelParser()
        parser.feed('<article id="srls">'+out+"</article>")
        self.assertEqual(parser.panels,["srls"])
        self.assertFalse(parser.active)

    def test_wrong_linked_result(self):
        report=json.loads(self.result.read_bytes())
        report["hardware_acceptance"]=True
        raw=(json.dumps(report,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/"wrong.json"
            p.write_bytes(raw)
            with self.assertRaisesRegex(ValueError,"aggregate identity"):
                load_ortatepe_srls_projection(p,RESULT_SHA,self.pdf,row())
            with self.assertRaisesRegex(ValueError,"reviewed SRLS result"):
                load_ortatepe_srls_projection(p,s.sha(raw),self.pdf,row())
            p=Path(tmp)/"linked.json"
            p.symlink_to(self.result)
            with self.assertRaises(ValueError):
                load_ortatepe_srls_projection(p,RESULT_SHA,self.pdf,row())

    def test_wrong_linked_pdf(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/"wrong.pdf"
            p.write_bytes(b"wrong")
            with self.assertRaisesRegex(ValueError,"PDF path/size"):
                load_ortatepe_srls_projection(self.result,RESULT_SHA,p,row())
            with p.open("wb") as f:
                f.write(b"%PDF-")
                f.truncate(s.PDF_BYTES)
            with self.assertRaisesRegex(ValueError,"PDF identity"):
                load_ortatepe_srls_projection(self.result,RESULT_SHA,p,row())
            p=Path(tmp)/"linked.pdf"
            p.symlink_to(self.pdf)
            with self.assertRaises(ValueError):
                load_ortatepe_srls_projection(self.result,RESULT_SHA,p,row())


if __name__=="__main__":
    unittest.main()

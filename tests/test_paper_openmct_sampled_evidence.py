import os
import re
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from oeal.paper_experiments import catalog, load_manifest
from tools.workbench import paper_openmct_sampled_evidence as p
from tools.workbench.paper_experiments import render_catalog


class OpenMCTEvidence(unittest.TestCase):
    @staticmethod
    def inputs():
        return (next(x for x in catalog()["entries"] if x["doi"]==p.DOI),
                next(x for x in load_manifest()["entries"] if x["doi"]==p.DOI))

    def test_default_blocked(self):
        row,raw=self.inputs()
        self.assertEqual(row["input_policy"],"blocked")
        self.assertIsNone(raw["entrypoint"])
        html=render_catalog(catalog(),include_historical=True,frontier_evidence_index=True)
        self.assertNotIn("openmct-sampled-control",html)
        r=re.search(r'<tr data-frontier-index-doi="'+re.escape(p.DOI)+r'">.*?</tr>',html)[0]
        self.assertEqual(r.count('data-frontier-unknown="1"'),6)
        self.assertIn("blocked_no_entrypoint",r)

    @unittest.skipUnless(os.getenv("OEAL_OPENMCT_RESULT"),"exact private result absent")
    def test_actual_opt_in(self):
        f=Path(os.environ["OEAL_OPENMCT_RESULT"]).resolve()
        row,raw=self.inputs()
        with patch("benchmarks.openmct_sampled_scope.replay",
                   side_effect=AssertionError("no replay")):
            loaded=p.load_openmct_sampled_projection(f,p.RESULT_SHA,row,raw)
            panel=p.render_local_openmct_sampled(loaded)
            html=render_catalog(catalog(),include_historical=True,frontier_evidence_index=True,
                                openmct_sampled_evidence=(f,p.RESULT_SHA))
        self.assertIn(panel,html)
        for text in ("metadata-only/blocked","14份实际日志","5,220","128,640","24.32→47.20%",
                     "本地读取0原始行","非原论文PDF","3s有限后缀2%时间","分辨率.001ms"):
            self.assertIn(text,panel)
        self.assertNotIn(str(f),html)
        r=re.search(r'<tr data-frontier-index-doi="'+re.escape(p.DOI)+r'">.*?</tr>',html)[0]
        self.assertEqual(r.count('data-frontier-unknown="1"'),4)
        self.assertEqual(r.count('data-frontier-scoped="1"'),2)
        self.assertIn("blocked_no_entrypoint",r)
        for dim in ("source","native","publication","hardware"):
            self.assertIn(f'<td data-frontier-dimension="{dim}"><span data-frontier-unknown',r)

    @unittest.skipUnless(os.getenv("OEAL_OPENMCT_RESULT"),"exact private result absent")
    def test_identity_negatives(self):
        f=Path(os.environ["OEAL_OPENMCT_RESULT"]).resolve()
        row,raw=self.inputs()
        for args in ((f,"0"*64,row,raw),
                     (f,p.RESULT_SHA,dict(row,remaining_gate="forged"),raw),
                     (f,p.RESULT_SHA,row,dict(raw,entrypoint="forged"))):
            with self.assertRaises(ValueError):
                p.load_openmct_sampled_projection(*args)
        with tempfile.TemporaryDirectory() as d:
            path=Path(d).resolve()
            alias=path/"alias.json"
            alias.symlink_to(f)
            with self.assertRaises(ValueError):
                p.load_openmct_sampled_projection(alias,p.RESULT_SHA,row,raw)
            bad=path/"bad.json"
            bad.write_bytes(f.read_bytes()+b"\n")
            with self.assertRaises(ValueError):
                p.load_openmct_sampled_projection(bad,p.RESULT_SHA,row,raw)


if __name__=="__main__":
    unittest.main()

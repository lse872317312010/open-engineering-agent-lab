import os
import re
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from oeal.paper_experiments import catalog, load_manifest
from tools.workbench import paper_hsu_experimental_tables_evidence as p
from tools.workbench.paper_experiments import render_catalog


class HsuTablePanel(unittest.TestCase):
    @staticmethod
    def inputs():
        return (next(x for x in catalog()["entries"] if x["doi"]==p.DOI),
                next(x for x in load_manifest()["entries"] if x["doi"]==p.DOI))

    def test_default_no_promotion(self):
        row,raw=self.inputs()
        self.assertEqual(row["input_policy"],"bundled")
        self.assertEqual(raw["entrypoint"]["path"],"benchmarks/reproduce_hsu_fft_delay.py")
        html=render_catalog(catalog(),include_historical=True,frontier_evidence_index=True)
        self.assertNotIn("hsu-experimental-tables",html)
        r=re.search(r'<tr data-frontier-index-doi="'+re.escape(p.DOI)+r'">.*?</tr>',html)[0]
        self.assertEqual(r.count('data-frontier-unknown="1"'),6)

    @unittest.skipUnless(os.getenv("OEAL_HSU_TABLES_RESULT"),"exact private result absent")
    def test_actual_scope_no_replay(self):
        f=Path(os.environ["OEAL_HSU_TABLES_RESULT"]).resolve()
        row,raw=self.inputs()
        with (patch("benchmarks.hsu_experimental_delay_tables.replay",
                    side_effect=AssertionError("no arithmetic rerun")),
              patch("benchmarks.reproduce_hsu_fft_delay.replay",
                    side_effect=AssertionError("no old simulation"))):
            loaded=p.load_hsu_experimental_tables_projection(f,p.RESULT_SHA,row,raw)
            panel=p.render_local_hsu_experimental_tables(loaded)
            html=render_catalog(catalog(),include_historical=True,frontier_evidence_index=True,
                                hsu_experimental_tables_evidence=(f,p.RESULT_SHA))
        self.assertIn(panel,html)
        for text in ("仅保留位置C0–C4","不赋予任何物理参数名称","7/10通过、3/10拒绝",
                     "未取得原PDF字节","2678Hz","2768→1385Hz","非作者错误判断"):
            self.assertIn(text,panel)
        self.assertNotIn(str(f),html)
        r=re.search(r'<tr data-frontier-index-doi="'+re.escape(p.DOI)+r'">.*?</tr>',html)[0]
        self.assertEqual(r.count('data-frontier-unknown="1"'),4)
        self.assertEqual(r.count('data-frontier-scoped="1"'),2)
        for dim in ("source","native","publication","hardware"):
            self.assertIn(f'<td data-frontier-dimension="{dim}"><span data-frontier-unknown',r)

    @unittest.skipUnless(os.getenv("OEAL_HSU_TABLES_RESULT"),"exact private result absent")
    def test_identity_negatives(self):
        f=Path(os.environ["OEAL_HSU_TABLES_RESULT"]).resolve()
        row,raw=self.inputs()
        for args in ((f,"0"*64,row,raw),
                     (f,p.RESULT_SHA,dict(row,remaining_gate="forged"),raw),
                     (f,p.RESULT_SHA,row,dict(raw,scope="forged"))):
            with self.assertRaises(ValueError):
                p.load_hsu_experimental_tables_projection(*args)
        with tempfile.TemporaryDirectory() as d:
            path=Path(d).resolve()
            alias=path/"alias.json"
            alias.symlink_to(f)
            with self.assertRaises(ValueError):
                p.load_hsu_experimental_tables_projection(alias,p.RESULT_SHA,row,raw)
            bad=path/"bad.json"
            bad.write_bytes(f.read_bytes()+b"\n")
            with self.assertRaises(ValueError):
                p.load_hsu_experimental_tables_projection(bad,p.RESULT_SHA,row,raw)


if __name__=="__main__":
    unittest.main()

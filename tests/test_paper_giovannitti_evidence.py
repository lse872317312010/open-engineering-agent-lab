"""Local Giovannitti projection identity, negative controls and optional real artifacts."""

import copy
import os
import tempfile
import unittest
from pathlib import Path

from tools.workbench import paper_giovannitti_evidence as panel


def row():
    return dict(doi=panel.DOI,input_policy="operator_local",intake_cohort="frontier_dec30",
                cohort_ref=None,source_status="author_code_and_data_required",
                entrypoint=dict(path=panel.ENTRY,module=panel.MODULE,sha256=panel.CODE_SHA))


class GiovannittiProjectionTests(unittest.TestCase):
    def test_wrong_identity_before_read(self):
        r=row()
        r["doi"]="10.1007/s10845-022-01934-x"
        with self.assertRaises(ValueError):
            panel.load_giovannitti_projection("missing",panel.RESULT_SHA,"missing",r)
        with self.assertRaises(ValueError):
            panel.load_giovannitti_projection("missing","0"*64,"missing",row())

    @unittest.skipUnless(os.getenv("OEAL_GIOVANNITTI_EVIDENCE_RESULT")
                         and os.getenv("OEAL_GIOVANNITTI_SOURCE"),"exact local evidence absent")
    def test_actual_source_and_scope(self):
        path=Path(os.environ["OEAL_GIOVANNITTI_EVIDENCE_RESULT"]).absolute()
        source=Path(os.environ["OEAL_GIOVANNITTI_SOURCE"]).absolute()
        p=panel.load_giovannitti_projection(path,panel.RESULT_SHA,source,row())
        page=panel.render_local_giovannitti(p)
        self.assertEqual(page,panel.render_local_giovannitti(p))
        for key in ("72,030", "2,401", "0.221–0.436", "0.00205488", "1.79791e-05",
                    "未实现完整机械闭环或硬件验收", "Table 3", "Table 4", panel.RESULT_SHA):
            self.assertIn(key,page)
        for key in (str(path),str(source),"<script","file://","data:image",
                    "Speeddata12.xlsx","Backlash_fit_30experiments_300_200.ipynb"):
            self.assertNotIn(key,page)
        self.assertEqual(page.count("<svg"),2)
        for key,value in (("hardware_acceptance",True),("measured_hardware_rows",1),
                          ("optimizer_rerun",True),("source_data_kind","measured"),
                          ("source_table4_actual_gap_measured",True)):
            v=copy.deepcopy(p["report"])
            v[key]=value
            with self.subTest(key=key),self.assertRaises(ValueError):
                panel._validate(v)
        v=copy.deepcopy(p["report"])
        v["runs"][0]["paper_clock_replay_rmse_rps"]=v["runs"][0]["replay_rmse_rps"]
        with self.assertRaises(ValueError):
            panel._validate(v)

    @unittest.skipUnless(os.getenv("OEAL_GIOVANNITTI_EVIDENCE_RESULT")
                         and os.getenv("OEAL_GIOVANNITTI_SOURCE"),"exact local evidence absent")
    def test_tamper_and_missing_source(self):
        original=Path(os.environ["OEAL_GIOVANNITTI_EVIDENCE_RESULT"]).absolute()
        source=Path(os.environ["OEAL_GIOVANNITTI_SOURCE"]).absolute()
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory).resolve()
            path=root/"result.json"
            path.write_bytes(original.read_bytes()+b" ")
            with self.assertRaises(ValueError):
                panel.load_giovannitti_projection(path,panel.RESULT_SHA,source,row())
            path.write_bytes(original.read_bytes())
            with self.assertRaises(ValueError):
                panel.load_giovannitti_projection(path,panel.RESULT_SHA,root,row())
            link=root/"linked.json"
            link.symlink_to(path)
            with self.assertRaises(ValueError):
                panel.load_giovannitti_projection(link,panel.RESULT_SHA,source,row())

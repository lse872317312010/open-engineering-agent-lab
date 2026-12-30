"""Marchal exact local inputs, result identity, and semantic scope checks."""

import copy
import os
import tempfile
import unittest
from pathlib import Path

from tools.workbench import paper_marchal_load_torque_evidence as panel


def row():
    return dict(doi=panel.DOI,input_policy="operator_local",
                source_status="author_code_and_data_required",
                intake_cohort="frontier_dec30",cohort_ref=None,
                entrypoint=dict(path=panel.ENTRY,module=panel.MODULE,sha256=panel.CODE_SHA))


class MarchalPanelTests(unittest.TestCase):
    def test_wrong_identity_before_read(self):
        m=row()
        m["doi"]="10.1177/17298806241228372"
        with self.assertRaises(ValueError):
            panel.load_marchal_projection("missing",panel.RESULT_SHA,"missing",m)
        with self.assertRaises(ValueError):
            panel.load_marchal_projection("missing","0"*64,"missing",row())

    @unittest.skipUnless(os.getenv("OEAL_MARCHAL_EVIDENCE_RESULT")
                         and os.getenv("OEAL_MARCHAL_SOURCE"),"reviewed local inputs absent")
    def test_exact_source_scope_and_render(self):
        path=Path(os.environ["OEAL_MARCHAL_EVIDENCE_RESULT"]).absolute()
        source=Path(os.environ["OEAL_MARCHAL_SOURCE"]).absolute()
        p=panel.load_marchal_projection(path,panel.RESULT_SHA,source,row())
        s=panel.render_local_marchal(p)
        self.assertEqual(s,panel.render_local_marchal(p))
        for word in ("152,212","304,424","4.002","tanh(20v)","sign(v)","2.0031",
                     "非独立力矩传感器测量",panel.RESULT_SHA,"<svg"):
            self.assertIn(word,s)
        for word in (str(source),str(path),"<script","file://","data:image",
                     "data_file_2_Exp1.txt","elastic_actuation.py"):
            self.assertNotIn(word,s)
        for key,value in (("hardware_acceptance",True),("source_measured_load_torque_rows",1),
                          ("source_CMA_ES_rerun",True),("data_license_unconfirmed",False)):
            r=copy.deepcopy(p["report"])
            r[key]=value
            with self.subTest(key=key),self.assertRaises(ValueError):
                panel._validate(r)
        r=copy.deepcopy(p["report"])
        r["per_file"][1]["no_elbow_frame_reversal_difference_rms_Nm"]=0.
        with self.assertRaises(ValueError):
            panel._validate(r)

    @unittest.skipUnless(os.getenv("OEAL_MARCHAL_EVIDENCE_RESULT")
                         and os.getenv("OEAL_MARCHAL_SOURCE"),"reviewed local inputs absent")
    def test_result_tamper_source_missing_and_link(self):
        source=Path(os.environ["OEAL_MARCHAL_SOURCE"]).absolute()
        original=Path(os.environ["OEAL_MARCHAL_EVIDENCE_RESULT"]).absolute()
        with tempfile.TemporaryDirectory() as d:
            root=Path(d).resolve()
            path=root/"result.json"
            path.write_bytes(original.read_bytes()+b" ")
            with self.assertRaises(ValueError):
                panel.load_marchal_projection(path,panel.RESULT_SHA,source,row())
            path.write_bytes(original.read_bytes())
            with self.assertRaises(ValueError):
                panel.load_marchal_projection(path,panel.RESULT_SHA,root,row())
            link=root/"linked.json"
            link.symlink_to(path)
            with self.assertRaises(ValueError):
                panel.load_marchal_projection(link,panel.RESULT_SHA,source,row())

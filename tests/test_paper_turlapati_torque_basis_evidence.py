"""Turlapati local result identity, rank and scope guards."""

import copy
import json
import tempfile
import unittest
from pathlib import Path

from benchmarks import frontier_turlapati_torque_basis as source
from tools.workbench import paper_turlapati_torque_basis_evidence as panel


def row():
    return dict(doi=panel.DOI,input_policy="bundled",
                source_status="indexed_exact_text_transcription",
                intake_cohort="frontier_dec30",cohort_ref=None,
                entrypoint=dict(path=panel.ENTRY,module=panel.MODULE,sha256=panel.CODE_SHA))


class TurlapatiPanelTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # Reviewed synthetic aggregate, not a platform-dependent recomputation.
        fixture=Path(__file__).resolve().parent/"fixtures"/"turlapati_reviewed_result.json"
        cls.raw=fixture.read_bytes()
        cls.result=json.loads(cls.raw)

    def test_portable_regeneration(self):
        # BLAS/SVD last bits can differ; scientific invariants must not.
        r=source.run()
        self.assertEqual(r["source_transcription_sha256"],panel.SOURCE_SHA)
        self.assertEqual(r["model_description_sha256"],panel.MODEL_SHA)
        self.assertEqual(r["native_holdout_evaluations"],6002)
        self.assertEqual(r["source_measured_raw_rows"],0)
        self.assertFalse(r["hardware_acceptance"])
        self.assertFalse(r["full_paper_acceptance"])
        for case in r["cases"]:
            rank=5 if case["state_family"]=="constant_positive" else (
                8 if case["mode"]=="literal_sum" else 9)
            self.assertEqual(case["rank"],rank)
        self.assertEqual(len(r["cases"]),18)
        for key in ("max_native_vs_reference_Nm","max_gauge_prediction_difference_Nm",
                    "max_external_residual_Nm","synthetic_load_contamination_residual_max_Nm"):
            self.assertLessEqual(r[key],1e-12)
        self.assertAlmostEqual(r["fitted_offset_Nm"]-r["shifted_offset_Nm"],.7)
        self.assertAlmostEqual(r["zero_velocity_literal_coulomb_Nm"],-.1)
        self.assertEqual(r["zero_velocity_piecewise_coulomb_Nm"],0.)

    def test_semantics_and_render(self):
        panel._bind(row())
        self.assertEqual(panel._digest(self.raw),panel.RESULT_SHA)
        panel._validate(self.result)
        p=dict(report=self.result,result_sha=panel.RESULT_SHA,code_sha=panel.CODE_SHA)
        html=panel.render_local_turlapati(p)
        self.assertEqual(html,panel.render_local_turlapati(p))
        for word in ("6,002","φ₊+φ₋=1","8/9","9/9","0.15","-0.145933","-0.845933",
                     "27%","11%",panel.RESULT_SHA,"<svg","未取得作者数据或 PDF 字节"):
            self.assertIn(word,html)
        for word in ("<script","file://","data:image","/workspace/","privateurl.xhtml"):
            self.assertNotIn(word,html)

    def test_scope_refusal(self):
        for key,value in (("hardware_acceptance",True),("source_measured_raw_rows",15),
                          ("author_basis_count_alpha_and_gate_unverified",False)):
            m=copy.deepcopy(self.result)
            m[key]=value
            with self.assertRaises(ValueError):
                panel._validate(m)
        m=copy.deepcopy(self.result)
        m["cases"][6]["rank"]=9
        with self.assertRaises(ValueError):
            panel._validate(m)

    def test_wrong_identity_before_read(self):
        m=row()
        m["doi"]="10.3390/s24237466"
        with self.assertRaises(ValueError):
            panel.load_turlapati_projection("missing",panel.RESULT_SHA,m)
        with self.assertRaises(ValueError):
            panel.load_turlapati_projection("missing","0"*64,row())

    def test_local_file_tamper_link(self):
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory).resolve()/"result.json"
            path.write_bytes(self.raw)
            p=panel.load_turlapati_projection(path,panel.RESULT_SHA,row())
            html=panel.render_local_turlapati(p)
            self.assertNotIn(str(path),html)
            path.write_bytes(self.raw+b" ")
            with self.assertRaises(ValueError):
                panel.load_turlapati_projection(path,panel.RESULT_SHA,row())
            path.write_bytes(self.raw)
            link=path.with_name("linked.json")
            link.symlink_to(path)
            with self.assertRaises(ValueError):
                panel.load_turlapati_projection(link,panel.RESULT_SHA,row())

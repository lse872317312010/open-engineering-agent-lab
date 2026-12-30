"""Private Bauer validation panel exact sources and aggregate scopes."""
import copy
import os
import tempfile
import unittest
from pathlib import Path

from oeal.paper_experiments import catalog, load_manifest
from tools.workbench import paper_bauer_validation_evidence as p

LOCAL=bool(os.getenv("OEAL_BAUER_VALIDATION_ROOT") and os.getenv("OEAL_BAUER_VALIDATION_RESULT"))


def row():
    return next(v for v in load_manifest()["entries"] if v["doi"]==p.DOI)


def assets():
    return (Path(os.environ["OEAL_BAUER_VALIDATION_RESULT"]).absolute(),
            Path(os.environ["OEAL_BAUER_VALIDATION_ROOT"]).absolute())


class BauerValidationPanelTests(unittest.TestCase):
    def test_raw_bind(self):
        c=row()
        p._bind(c)
        with self.assertRaises(ValueError):
            p._bind(next(v for v in catalog()["entries"] if v["doi"]==p.DOI))
        with self.assertRaises(ValueError):
            p.load_bauer_validation_projection("","0"*64,"",c)
        c["intake_cohort"]="bad"
        with self.assertRaises(ValueError):
            p._bind(c)

    @unittest.skipUnless(LOCAL,"exact operator-local assets absent")
    def test_actual_display(self):
        result,root=assets()
        r=p.load_bauer_validation_projection(result,p.RESULT_SHA,root,row())
        html=p.render_local_bauer_validation(r)
        self.assertEqual(html,p.render_local_bauer_validation(r))
        for s in ("4,348,800","17,395,200","2.5/25/100ms","7/8","142.33J",
                  "0.89566","1.31626","1.02680","1.16334","0.8427","1.3073",
                  "不是相对实测误差收敛",p.RESULT_SHA):
            self.assertIn(s,html)
        for s in (str(result),str(root),"<script","<img","file://","data:image"):
            self.assertNotIn(s,html)
        for k in ("source_table_II_exact_reproduced","original_Kalman_reproduced",
                  "source_model_refit","cooldown_motor_enable_measured",
                  "native_direct_every_interval","hardware_acceptance","full_paper_acceptance"):
            v=copy.deepcopy(r)
            v[k]=True
            with self.assertRaises(ValueError):
                p._validate(v)
        v=copy.deepcopy(r)
        v["results"][0]["period_s"]=.025
        with self.assertRaises(ValueError):
            p._validate(v)

    @unittest.skipUnless(LOCAL,"exact operator-local assets absent")
    def test_tamper_links(self):
        result,root=assets()
        with tempfile.TemporaryDirectory() as td:
            q=Path(td).resolve()/"result"
            q.write_bytes(result.read_bytes()[:-1]+b"x")
            with self.assertRaises(ValueError):
                p.load_bauer_validation_projection(q,p.RESULT_SHA,root,row())
            q.unlink()
            q.symlink_to(result)
            with self.assertRaises(ValueError):
                p.load_bauer_validation_projection(q,p.RESULT_SHA,root,row())
            q.unlink()
            q.symlink_to(root,target_is_directory=True)
            with self.assertRaises(ValueError):
                p.load_bauer_validation_projection(result,p.RESULT_SHA,q,row())

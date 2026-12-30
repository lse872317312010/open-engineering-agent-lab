"""Private BAM complete-log measured holdout display regression."""
import copy
import os
import tempfile
import unittest
from pathlib import Path

from oeal.paper_experiments import catalog, load_manifest
from tools.workbench import paper_bam_momentum_holdout_evidence as p

LOCAL=bool(os.getenv("OEAL_BAM_EROB_SOURCE") and os.getenv("OEAL_BAM_HOLDOUT_RESULT"))


def row():
    return next(v for v in load_manifest()["entries"] if v["doi"]==p.DOI)


def assets():
    return (Path(os.environ["OEAL_BAM_HOLDOUT_RESULT"]).absolute(),
            Path(os.environ["OEAL_BAM_EROB_SOURCE"]).absolute())


class BAMMomentumPanelTests(unittest.TestCase):
    def test_raw_bind(self):
        c=row()
        p._bind(c)
        with self.assertRaises(ValueError):
            p._bind(next(v for v in catalog()["entries"] if v["doi"]==p.DOI))
        with self.assertRaises(ValueError):
            p.load_bam_momentum_holdout_projection("","0"*64,"",c)
        c["intake_cohort"]="bad"
        with self.assertRaises(ValueError):
            p._bind(c)

    @unittest.skipUnless(LOCAL,"reviewed local assets absent")
    def test_actual_display(self):
        res,root=assets()
        r=p.load_bam_momentum_holdout_projection(res,p.RESULT_SHA,root,row())
        html=p.render_local_bam_momentum_holdout(r)
        self.assertEqual(html,p.render_local_bam_momentum_holdout(r))
        for s in ("360,060","39训练/21留出","2799","126000","0.53044","0.27591","0.15133",
                  "36600","原作者训练成员未知","不作因果推断",p.RESULT_SHA):
            self.assertIn(s,html)
        for s in (str(res),str(root),"<script","<img","file://","data:image"):
            self.assertNotIn(s,html)
        for key in ("train_fit_uses_heldout","author_original_membership_known",
                    "measured_flux_or_friction_torque_truth_available",
                    "author_optimizer_reproduced","physical_cause_identified",
                    "hardware_acceptance"):
            v=copy.deepcopy(r)
            v[key]=True
            with self.assertRaises(ValueError):
                p._validate(v)
        v=copy.deepcopy(r)
        v["heldout_forward_rollouts"][0]["ticks"]=125999
        with self.assertRaises(ValueError):
            p._validate(v)

    @unittest.skipUnless(LOCAL,"reviewed local assets absent")
    def test_tamper_links(self):
        res,root=assets()
        with tempfile.TemporaryDirectory() as td:
            q=Path(td).resolve()/"result"
            q.write_bytes(res.read_bytes()[:-1]+b"x")
            with self.assertRaises(ValueError):
                p.load_bam_momentum_holdout_projection(q,p.RESULT_SHA,root,row())
            q.unlink()
            q.symlink_to(res)
            with self.assertRaises(ValueError):
                p.load_bam_momentum_holdout_projection(q,p.RESULT_SHA,root,row())
            q.unlink()
            q.symlink_to(root,target_is_directory=True)
            with self.assertRaises(ValueError):
                p.load_bam_momentum_holdout_projection(res,p.RESULT_SHA,q,row())

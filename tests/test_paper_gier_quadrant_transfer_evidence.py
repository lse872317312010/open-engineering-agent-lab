"""Gier measured transfer private panel strict local inputs."""
import copy
import os
import tempfile
import unittest
from pathlib import Path

from benchmarks.paper_inventory import inventory
from oeal.paper_experiments import catalog, load_manifest
from tools.workbench import paper_gier_quadrant_transfer_evidence as p

KEYS = ("OEAL_GIER_TRANSFER_RESULT","OEAL_GIER_PDF","OEAL_GIER_EXPERIMENT","OEAL_GIER_FEM")
LOCAL = all(os.getenv(k) for k in KEYS)


def rows():
    return (
        next(v for v in inventory()[0] if v["doi"] == p.DOI),
        next(v for v in load_manifest()["entries"] if v["doi"] == p.DOI),
    )


def assets():
    return tuple(Path(os.environ[k]).absolute() for k in KEYS)


class GierTransferPanelTests(unittest.TestCase):
    def test_raw_bind(self):
        h,c = rows()
        p._bind(h,c)
        with self.assertRaises(ValueError):
            p._bind(h,next(v for v in catalog()["entries"] if v["doi"] == p.DOI))
        with self.assertRaises(ValueError):
            p.load_gier_quadrant_transfer_projection("","0"*64,"","","",h,c)
        h["group"] = "A"
        with self.assertRaises(ValueError):
            p._bind(h,c)

    @unittest.skipUnless(LOCAL,"exact reviewed local sources absent")
    def test_actual_display(self):
        res,pdf,exp,fem = assets()
        h,c = rows()
        r = p.load_gier_quadrant_transfer_projection(res,p.RESULT_SHA,pdf,exp,fem,h,c)
        html = p.render_local_gier_quadrant_transfer(r)
        self.assertEqual(html,p.render_local_gier_quadrant_transfer(r))
        for s in ("2084","990","490","26个q=0","250.80A","1.836","4.060","14.806",
                  "0.789","2.159","0.03250","0.01948","非直接测量真值","闭环准入",p.RESULT_SHA):
            self.assertIn(s,html)
        for s in (*map(str,assets()),"<script","<img","file://","data:image"):
            self.assertNotIn(s,html)
        for k in ("target_flux_is_direct_measured_truth",
                  "reflection_is_author_identification_procedure","physical_cause_identified",
                  "full_paper_acceptance","hardware_acceptance"):
            v = copy.deepcopy(r)
            v[k] = True
            with self.assertRaises(ValueError):
                p._validate(v)
        v = copy.deepcopy(r)
        v["conditional_pairs"][0]["target_both_inside_250A_count"] = 495
        with self.assertRaises(ValueError):
            p._validate(v)

    @unittest.skipUnless(LOCAL,"exact reviewed local sources absent")
    def test_tamper_links(self):
        res,pdf,exp,fem = assets()
        h,c = rows()
        with tempfile.TemporaryDirectory() as d:
            q = Path(d).resolve()/"result"
            q.write_bytes(res.read_bytes()[:-1]+b"x")
            with self.assertRaises(ValueError):
                p.load_gier_quadrant_transfer_projection(q,p.RESULT_SHA,pdf,exp,fem,h,c)
            q.unlink()
            q.symlink_to(pdf)
            with self.assertRaises(ValueError):
                p.source.exact(q,p.source.PDF_SIZE,p.source.PDF_SHA)
            q.unlink()
            q.symlink_to(exp)
            with self.assertRaises(ValueError):
                p.source.exact(q,p.source.SUP_SIZE,p.source.measured.SUPPLEMENT_SHA256)
            q.unlink()
            q.symlink_to(fem)
            with self.assertRaises(ValueError):
                p.source.exact(q,9556860,p.source.fem.FEM_SHA)

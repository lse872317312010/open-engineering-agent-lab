"""Source-bound private He panel tests, independently of regenerated numerical bytes."""

import copy
import os
import tempfile
import unittest
from pathlib import Path

from benchmarks.paper_inventory import inventory
from oeal.paper_experiments import catalog, load_manifest
from tools.workbench import paper_he_source_sweep_evidence as p


def rows():
    h=next(v for v in inventory()[0] if v["doi"]==p.DOI)
    c=next(v for v in load_manifest()["entries"] if v["doi"]==p.DOI)
    return h,c


LOCAL=bool(os.getenv("OEAL_HE_SWEEP_PDF") and os.getenv("OEAL_HE_SWEEP_RESULT"))


class HeSweepPanelTests(unittest.TestCase):
    def test_bind_raw_manifest_not_public_projection(self):
        h,c=rows()
        p._bind(h,c)
        projected=next(v for v in catalog()["entries"] if v["doi"]==p.DOI)
        with self.assertRaises(ValueError):
            p._bind(h,projected)
        with self.assertRaises(ValueError):
            p.load_he_sweep_projection("missing","0"*64,"missing",h,c)
        h["group"]="A"
        with self.assertRaises(ValueError):
            p.load_he_sweep_projection("missing",p.RESULT_SHA,"missing",h,c)

    @unittest.skipUnless(LOCAL,"reviewed operator-local He aggregate/source absent")
    def test_exact_source_display_and_negatives(self):
        h,c=rows()
        src=Path(os.environ["OEAL_HE_SWEEP_PDF"]).absolute()
        res=Path(os.environ["OEAL_HE_SWEEP_RESULT"]).absolute()
        v=p.load_he_sweep_projection(res,p.RESULT_SHA,src,h,c)
        text=p.render_local_he_sweep(v)
        self.assertEqual(text,p.render_local_he_sweep(v))
        for s in ("52/54","+4.08","+4.71","-4.0845","-4.7183","-11.20","6/6",
                  "8.797697","非原论文FFRLS","0行原始测量","独立于既有Fig.11–14",p.RESULT_SHA):
            self.assertIn(s,text)
        for s in (str(src),str(res),"<script","file://","data:image","source_sweeps"):
            self.assertNotIn(s,text)
        for key,val in (("source_FFRLS_replay",True),("hardware_acceptance",True),
                        ("native_ratio_evaluations",53),("source_raw_measurement_rows",1)):
            r=copy.deepcopy(v["report"])
            r[key]=val
            with self.subTest(key=key),self.assertRaises(ValueError):
                p._validate(r)
        r=copy.deepcopy(v["report"])
        r["fixed_nominal_incompatible"][0]["printed_percent"]=-4.08
        with self.assertRaises(ValueError):
            p._validate(r)
        r=copy.deepcopy(v["report"])
        r["source_methods"][2]["euler_comp_percent"]=-1.2
        with self.assertRaises(ValueError):
            p._validate(r)

    @unittest.skipUnless(LOCAL,"reviewed operator-local He aggregate/source absent")
    def test_tamper_links_missing(self):
        h,c=rows()
        src=Path(os.environ["OEAL_HE_SWEEP_PDF"]).absolute()
        res=Path(os.environ["OEAL_HE_SWEEP_RESULT"]).absolute()
        with tempfile.TemporaryDirectory() as d:
            root=Path(d).resolve()
            q=root/"result.json"
            q.write_bytes(res.read_bytes()+b" ")
            with self.assertRaises(ValueError):
                p.load_he_sweep_projection(q,p.RESULT_SHA,src,h,c)
            q.write_bytes(res.read_bytes())
            bad=root/"bad.pdf"
            raw=src.read_bytes()
            bad.write_bytes(raw[:-1]+bytes([raw[-1]^1]))
            for wrong in (bad,root/"missing.pdf"):
                with self.assertRaises(ValueError):
                    p.load_he_sweep_projection(q,p.RESULT_SHA,wrong,h,c)
            for link,target in ((root/"linked.pdf",src),(root/"linked.json",q)):
                link.symlink_to(target)
            with self.assertRaises(ValueError):
                p.load_he_sweep_projection(q,p.RESULT_SHA,root/"linked.pdf",h,c)
            with self.assertRaises(ValueError):
                p.load_he_sweep_projection(root/"linked.json",p.RESULT_SHA,src,h,c)

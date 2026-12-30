"""Strict local Hu budget display checks, independent from optional vector parser."""

import copy
import os
import tempfile
import unittest
from pathlib import Path

from benchmarks.paper_inventory import inventory
from oeal.paper_experiments import catalog, load_manifest
from tools.workbench import paper_hu_source_budget_evidence as p


def rows():
    h=next(v for v in inventory()[0] if v["doi"]==p.DOI)
    c=next(v for v in load_manifest()["entries"] if v["doi"]==p.DOI)
    return h,c


LOCAL=bool(os.getenv("OEAL_HU_BUDGET_PDF") and os.getenv("OEAL_HU_BUDGET_RESULT"))


class HuBudgetPanelTests(unittest.TestCase):
    def test_bind_raw_manifest_not_public_projection(self):
        h,c=rows()
        p._bind(h,c)
        projected=next(v for v in catalog()["entries"] if v["doi"]==p.DOI)
        with self.assertRaises(ValueError):
            p._bind(h,projected)
        with self.assertRaises(ValueError):
            p.load_hu_budget_projection("missing","0"*64,"missing",h,c)
        h["group"]="B"
        with self.assertRaises(ValueError):
            p.load_hu_budget_projection("missing",p.RESULT_SHA,"missing",h,c)

    @unittest.skipUnless(LOCAL,"reviewed operator-local Hu aggregate/source absent")
    def test_exact_display_scope_and_negatives(self):
        h,c=rows()
        src=Path(os.environ["OEAL_HU_BUDGET_PDF"]).absolute()
        res=Path(os.environ["OEAL_HU_BUDGET_RESULT"]).absolute()
        v=p.load_hu_budget_projection(res,p.RESULT_SHA,src,h,c)
        text=p.render_local_hu_budget(v)
        self.assertEqual(text,p.render_local_hu_budget(v))
        for s in ("20个矢量","0/10","34.750","0.0450","203次","165组","8.2µs",
                  "11.8% CPU","WCET","录用稿","Fig.13","0行作者原始测量",p.RESULT_SHA):
            self.assertIn(s,text)
        for s in (str(src),str(res),"<script","file://","data:image","conditional_epoch_cases"):
            self.assertNotIn(s,text)
        for k,val in (("wcet_measured",True),("hardware_acceptance",True),
                      ("author_firmware_run",True),("source_raw_measurement_rows",1),
                      ("source_fig16_markers_within_geometry_guard",19)):
            r=copy.deepcopy(v["report"])
            r[k]=val
            with self.subTest(key=k),self.assertRaises(ValueError):
                p._validate(r)
        r=copy.deepcopy(v["report"])
        r["conditional_epoch_cases"][-1]["average_meets_deadline"]=False
        with self.assertRaises(ValueError):
            p._validate(r)
        r=copy.deepcopy(v["report"])
        r["source_fig16_marker_comparison"][0]["one_per_cycle_diff_pp"]=0.
        with self.assertRaises(ValueError):
            p._validate(r)

    @unittest.skipUnless(LOCAL,"reviewed operator-local Hu aggregate/source absent")
    def test_tamper_links_and_missing(self):
        h,c=rows()
        src=Path(os.environ["OEAL_HU_BUDGET_PDF"]).absolute()
        res=Path(os.environ["OEAL_HU_BUDGET_RESULT"]).absolute()
        with tempfile.TemporaryDirectory() as d:
            root=Path(d).resolve()
            q=root/"result.json"
            q.write_bytes(res.read_bytes()+b" ")
            with self.assertRaises(ValueError):
                p.load_hu_budget_projection(q,p.RESULT_SHA,src,h,c)
            q.write_bytes(res.read_bytes())
            bad=root/"bad.pdf"
            raw=src.read_bytes()
            bad.write_bytes(raw[:-1]+bytes([raw[-1]^1]))
            for wrong in (bad,root/"missing.pdf"):
                with self.assertRaises(ValueError):
                    p.load_hu_budget_projection(q,p.RESULT_SHA,wrong,h,c)
            for link,target in ((root/"linked.pdf",src),(root/"linked.json",q)):
                link.symlink_to(target)
            with self.assertRaises(ValueError):
                p.load_hu_budget_projection(q,p.RESULT_SHA,root/"linked.pdf",h,c)
            with self.assertRaises(ValueError):
                p.load_hu_budget_projection(root/"linked.json",p.RESULT_SHA,src,h,c)

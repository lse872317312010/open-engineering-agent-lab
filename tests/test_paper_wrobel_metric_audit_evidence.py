"""Actual exact reviewed Wrobel aggregate; no regenerated output byte assumptions."""

import copy
import json
import os
import tempfile
import unittest
from pathlib import Path

from benchmarks.paper_inventory import inventory
from tools.workbench import paper_wrobel_metric_audit_evidence as p


def rows():
    historical,_=inventory()
    h=next(v for v in historical if v["doi"]==p.DOI)
    a=json.loads((p.ROOT/"src/oeal/data/paper-experiments.json").read_text())["entries"]
    return h,next(v for v in a if v["doi"]==p.DOI)


LOCAL=bool(os.getenv("OEAL_WROBEL_PDF") and os.getenv("OEAL_WROBEL_METRIC_RESULT"))


class WrobelMetricPanelTests(unittest.TestCase):
    def test_bind_existing_fixed24_and_fig7(self):
        h,c=rows()
        p._bind(h,c)
        with self.assertRaises(ValueError):
            p.load_wrobel_metric_projection("missing","0"*64,"missing",h,c)
        h["group"]="A"
        with self.assertRaises(ValueError):
            p.load_wrobel_metric_projection("missing",p.RESULT_SHA,"missing",h,c)

    @unittest.skipUnless(LOCAL,"reviewed operator-local Wrobel aggregate/source absent")
    def test_exact_display_and_negative_scope(self):
        h,c=rows()
        res=Path(os.environ["OEAL_WROBEL_METRIC_RESULT"]).absolute()
        source=Path(os.environ["OEAL_WROBEL_PDF"]).absolute()
        v=p.load_wrobel_metric_projection(res,p.RESULT_SHA,source,h,c)
        text=p.render_local_wrobel_metric(v)
        self.assertEqual(text,p.render_local_wrobel_metric(v))
        for word in ("27/28","8/12","4/12","212.1","210.638","211.928","13/6","57.665",
                     "不推断作者错误","Fig.7","未重放Fig.4/5",p.RESULT_SHA):
            self.assertIn(word,text)
        for word in (str(res),str(source),"<script","file://","data:image","source_table1"):
            self.assertNotIn(word,text)
        for k, val in (("hardware_acceptance",True),("source_raw_measurement_rows",1),
                       ("source_fig4_5_simulation_run",True),("printed_ratio_rounding_compatible",28)):
            r=copy.deepcopy(v["report"])
            r[k]=val
            with self.subTest(key=k),self.assertRaises(ValueError):
                p._validate(r)
        r=copy.deepcopy(v["report"])
        r["source_table2"][1]["single_vs_two_layer"]["rounding_compatible"]=True
        with self.assertRaises(ValueError):
            p._validate(r)
        r=copy.deepcopy(v["report"])
        r["signed_weight_sum_alone_cases"][-1]["signed_weighted_error"]=0.
        with self.assertRaises(ValueError):
            p._validate(r)

    @unittest.skipUnless(LOCAL,"reviewed operator-local Wrobel aggregate/source absent")
    def test_workbench_binds_raw_manifest_not_projected_row(self):
        from oeal.paper_experiments import catalog
        from tools.workbench.paper_experiments import render_catalog

        result = Path(os.environ["OEAL_WROBEL_METRIC_RESULT"]).resolve()
        pdf = Path(os.environ["OEAL_WROBEL_PDF"]).resolve()
        public = catalog()
        page = render_catalog(
            public, include_historical=True, wrobel_metric_evidence=(result,p.RESULT_SHA,pdf)
        )
        self.assertEqual(page.count('data-doi="10.3390/en18236113"'), 1)
        self.assertIn("27/28", page)
        bad = copy.deepcopy(public)
        row = next(v for v in bad["entries"] if v["doi"] == p.DOI)
        row["scope"] = "tampered"
        with self.assertRaises(ValueError):
            render_catalog(
                bad, include_historical=True, wrobel_metric_evidence=(result,p.RESULT_SHA,pdf)
            )

    @unittest.skipUnless(LOCAL,"reviewed operator-local Wrobel aggregate/source absent")
    def test_tamper_links_and_missing(self):
        h,c=rows()
        res=Path(os.environ["OEAL_WROBEL_METRIC_RESULT"]).absolute()
        source=Path(os.environ["OEAL_WROBEL_PDF"]).absolute()
        with tempfile.TemporaryDirectory() as d:
            root=Path(d).resolve()
            q=root/"result.json"
            q.write_bytes(res.read_bytes()+b" ")
            with self.assertRaises(ValueError):
                p.load_wrobel_metric_projection(q,p.RESULT_SHA,source,h,c)
            q.write_bytes(res.read_bytes())
            bad=root/"bad.pdf"
            raw=source.read_bytes()
            bad.write_bytes(raw[:-1]+bytes([raw[-1]^1]))
            for wrong in (bad,root/"missing.pdf"):
                with self.assertRaises(ValueError):
                    p.load_wrobel_metric_projection(q,p.RESULT_SHA,wrong,h,c)
            for link,target in ((root/"link.pdf",source),(root/"link.json",q)):
                link.symlink_to(target)
            with self.assertRaises(ValueError):
                p.load_wrobel_metric_projection(q,p.RESULT_SHA,root/"link.pdf",h,c)
            with self.assertRaises(ValueError):
                p.load_wrobel_metric_projection(root/"link.json",p.RESULT_SHA,source,h,c)

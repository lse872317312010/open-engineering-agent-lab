"""Private exact oversized VOR and scoped I/F aggregate compatibility."""
import copy
import os
import re
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from oeal.paper_experiments import catalog, load_manifest
from tools.workbench import paper_zhou_if_load_evidence as p
from tools.workbench.paper_experiments import render_catalog

ACTUAL=os.getenv("OEAL_ZHOU_IF_PDF") and os.getenv("OEAL_ZHOU_IF_RESULT")
INDEX=r'<section class="panel" aria-label="前沿按论文核验范围"[^>]*>.*?</section>'


def rows():
    return (catalog(doi=p.DOI)["entries"][0],
            next(a for a in load_manifest()["entries"] if a["doi"]==p.DOI))


def cell(page,dim):
    r=re.search(rf'<tr data-frontier-index-doi="{re.escape(p.DOI)}">(.*?)</tr>',page)
    c=re.search(rf'<td data-frontier-dimension="{dim}">(.*?)</td>',r.group(1))
    return c.group(1)


class ZhouIFPanelTests(unittest.TestCase):
    def test_default_and_invalid_identity(self):
        c=catalog(doi=p.DOI)
        row,raw=rows()
        self.assertNotIn('data-local-evidence="zhou-if-load"',render_catalog(c))
        for a,b in ((dict(row,queue_match="not_in_queue"),raw),
                    (dict(row,remaining_gate="fabricated"),raw),
                    (row,dict(raw,remaining_gate="fabricated"))):
            with self.assertRaisesRegex(ValueError,"canonical Zhou"):
                p.load_zhou_if_load_projection("missing",p.RESULT_SHA,"missing",a,b)
        with self.assertRaisesRegex(ValueError,"reviewed"):
            p.load_zhou_if_load_projection("missing","0"*64,"missing",row,raw)
        with self.assertRaisesRegex(ValueError,"requires result"):
            render_catalog(c,zhou_if_load_evidence=("missing",p.RESULT_SHA))
        with self.assertRaisesRegex(ValueError,"canonical frontier"):
            render_catalog(catalog(doi="10.1109/tte.2025.3619989"),
                           zhou_if_load_evidence=("missing",p.RESULT_SHA,"missing"))
        forged=copy.deepcopy(c)
        forged["entries"][0]["gates"]["native"]="pass"
        with self.assertRaisesRegex(ValueError,"differs"):
            render_catalog(forged,frontier_evidence_index=True,
                           zhou_if_load_evidence=("missing",p.RESULT_SHA,"missing"))

    @unittest.skipUnless(ACTUAL,"reviewed local exact oversized PDF/result absent")
    def test_actual_hash_only_and_join(self):
        result=Path(os.environ["OEAL_ZHOU_IF_RESULT"]).absolute()
        pdf=Path(os.environ["OEAL_ZHOU_IF_PDF"]).absolute()
        args=(result,p.RESULT_SHA,pdf)
        r=p.load_zhou_if_load_projection(*args,*rows())
        html=p.render_local_zhou_if_load(r)
        for term in ("17.060","16.990","17.130","RMS","0.9","81,667","847",
                     "19.5208","1388","2.0525","4.0608","2.0534","-0.034012",
                     "不是作者","未复现",p.RESULT_SHA):
            self.assertIn(term,html)
        for term in (str(result),str(pdf),"<img","<svg","<script","data:image","file://"):
            self.assertNotIn(term,html)
        c=catalog(doi=p.DOI)
        with patch("benchmarks.zhou_if_load_scope.run",side_effect=AssertionError("run")), \
             patch("benchmarks.zhou_if_load_scope.verify_source",
                   side_effect=AssertionError("source parser")):
            page=render_catalog(c,zhou_if_load_evidence=args)
            self.assertIn(html,page)
        joined=copy.deepcopy(c)
        joined["queue_sha256"]="a"*64
        joined["entries"][0].update(queue_match="matched",queue_metadata=dict(
            doi=p.DOI,title="Metadata only",year=2026,evidence_level="metadata_only"))
        self.assertIn(html,render_catalog(joined,zhou_if_load_evidence=args))
        changed=copy.deepcopy(r)
        changed["native"][1]["actual_over_cap_1pct_ticks"]=0
        with self.assertRaisesRegex(ValueError,"cap"):
            p.validate(changed)

    @unittest.skipUnless(ACTUAL,"reviewed local exact oversized PDF/result absent")
    def test_actual_tamper_and_typed_index(self):
        result=Path(os.environ["OEAL_ZHOU_IF_RESULT"]).absolute()
        pdf=Path(os.environ["OEAL_ZHOU_IF_PDF"]).absolute()
        args=(result,p.RESULT_SHA,pdf)
        with tempfile.TemporaryDirectory() as d:
            td=Path(d).resolve()
            bad=td/"bad.json"
            bad.write_bytes(result.read_bytes()+b" ")
            link=td/"linked.json"
            link.symlink_to(result)
            for x in (bad,link,td/"missing"):
                with self.assertRaises(ValueError):
                    p.load_zhou_if_load_projection(x,p.RESULT_SHA,pdf,*rows())
            linkpdf=td/"link.pdf"
            linkpdf.symlink_to(pdf)
            for x in (linkpdf,td/"missing.pdf"):
                with self.assertRaises(ValueError):
                    p.load_zhou_if_load_projection(result,p.RESULT_SHA,x,*rows())
            # Same-size sparse wrong PDF exercises actual stream digest rejection,
            # not a duplicate source file or source parser.
            wrong=td/"wrong.pdf"
            with wrong.open("wb") as f:
                f.write(b"%PDF-")
                f.truncate(74978292)
            with self.assertRaisesRegex(ValueError,"PDF identity"):
                p.load_zhou_if_load_projection(result,p.RESULT_SHA,wrong,*rows())
        c=catalog()
        old=render_catalog(c,include_historical=True,zhou_if_load_evidence=args)
        page=render_catalog(c,include_historical=True,zhou_if_load_evidence=args,
                            frontier_evidence_index=True)
        self.assertEqual(re.sub(INDEX,"",page),old)
        self.assertEqual(page.count('data-frontier-index-doi="'),91)
        self.assertEqual(page.count('data-historical-gate="'),240)
        self.assertEqual(page.count('data-frontier-scoped="1"'),4)
        self.assertEqual(page.count('data-frontier-unknown="1"'),542)
        for dim in ("publication","hardware"):
            self.assertIn("本次未加载相应核验凭证",cell(page,dim))
        self.assertIn("81667",cell(page,"native"))
        self.assertIn("847",cell(page,"native"))
        self.assertIn("1388",cell(page,"diagnostic"))

    @unittest.skipUnless(ACTUAL and os.getenv("OEAL_ZHOU_IF_OLD"),
                         "reviewed previous flux observer fixture absent")
    def test_prior_panel_exact_coexistence(self):
        result=Path(os.environ["OEAL_ZHOU_IF_RESULT"]).absolute()
        pdf=Path(os.environ["OEAL_ZHOU_IF_PDF"]).absolute()
        prior=Path(os.environ["OEAL_ZHOU_IF_OLD"]).absolute()
        c=catalog(doi=p.DOI)
        opts=dict(zhou_variable_flux_evidence=prior)
        before=render_catalog(c,**opts)
        after=render_catalog(c,**opts,zhou_if_load_evidence=(result,p.RESULT_SHA,pdf))
        self.assertEqual(after.count('data-local-evidence="zhou-if-load"'),1)
        from tools.workbench.paper_zhou_variable_flux_evidence import (
            load_zhou_variable_flux_projection,
            render_local_zhou_variable_flux,
        )
        pane=render_local_zhou_variable_flux(load_zhou_variable_flux_projection(prior))
        self.assertIn(pane,before)
        self.assertIn(pane,after)

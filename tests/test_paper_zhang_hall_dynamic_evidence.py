"""Private exact source aggregate render and original pane compatibility."""
import copy
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from oeal.paper_experiments import catalog, load_manifest
from tools.workbench import paper_zhang_hall_dynamic_evidence as p
from tools.workbench.paper_experiments import render_catalog
from tools.workbench.paper_zhang_hall_evidence import (
    REVIEWED_RESULT_SHA,
    load_zhang_hall_projection,
    render_local_zhang_hall,
)


def rows():
    return (catalog(doi=p.DOI)["entries"][0],
            next(a for a in load_manifest()["entries"] if a["doi"]==p.DOI))


ACTUAL=os.getenv("OEAL_ZHANG_HALL_DYNAMIC_RESULT") and os.getenv("OEAL_ZHANG_HALL_DYNAMIC_PDF")


class ZhangHallDynamicPanelTests(unittest.TestCase):
    def test_default_and_canonical_negative(self):
        row,raw=rows()
        c=catalog(doi=p.DOI)
        self.assertNotIn("zhang-hall-dynamic-aperture",render_catalog(c))
        for a,b in ((dict(row,queue_match="not_in_queue"),raw),
                    (dict(row,remaining_gate="fabricated"),raw),
                    (row,dict(raw,remaining_gate="fabricated"))):
            with self.assertRaisesRegex(ValueError,"canonical Zhang Hall Fig24"):
                p.load_zhang_hall_dynamic_projection("missing",p.RESULT_SHA,"missing",a,b)
        with self.assertRaisesRegex(ValueError,"reviewed"):
            p.load_zhang_hall_dynamic_projection("missing","0"*64,"missing",row,raw)
        with self.assertRaisesRegex(ValueError,"requires result"):
            render_catalog(c,zhang_hall_dynamic_evidence=("missing",p.RESULT_SHA))
        with self.assertRaisesRegex(ValueError,"canonical frontier"):
            render_catalog(catalog(doi="10.1109/tte.2025.3619989"),
                           zhang_hall_dynamic_evidence=("missing",p.RESULT_SHA,"missing"))

    @unittest.skipUnless(ACTUAL,"exact local result/PDF absent")
    def test_actual_hash_only_join(self):
        result=Path(os.environ["OEAL_ZHANG_HALL_DYNAMIC_RESULT"]).absolute()
        pdf=Path(os.environ["OEAL_ZHANG_HALL_DYNAMIC_PDF"]).absolute()
        args=(result,p.RESULT_SHA,pdf)
        r=p.load_zhang_hall_dynamic_projection(*args,*rows())
        html=p.render_local_zhang_hall_dynamic(r)
        for term in ("4.60544","4.82220","90%","46/48","1420","284","197.0%",
                     "185.7%","14.775","11.141","11.2246","3.9167","秩1",
                     "MCCF/PLL","未取得",p.RESULT_SHA):
            self.assertIn(term,html)
        for term in (str(result),str(pdf),"<img","<svg","<script","data:image","file://"):
            self.assertNotIn(term,html)
        c=catalog(doi=p.DOI)
        with patch("benchmarks.zhang_hall_dynamic_aperture.run",
                   side_effect=AssertionError("run")), \
             patch("benchmarks.zhang_hall_dynamic_aperture.display",
                   side_effect=AssertionError("decode")):
            page=render_catalog(c,zhang_hall_dynamic_evidence=args)
            self.assertIn(html,page)
            self.assertEqual(page.count('data-local-evidence="zhang-hall-dynamic-aperture"'),1)
        joined=copy.deepcopy(c)
        joined["queue_sha256"]="a"*64
        joined["entries"][0].update(queue_match="matched",queue_metadata=dict(
            doi=p.DOI,title="Metadata only",year=2026,evidence_level="metadata_only"))
        self.assertIn(html,render_catalog(joined,zhang_hall_dynamic_evidence=args))
        joined["entries"][0]["remaining_gate"]="fabricated"
        with self.assertRaisesRegex(ValueError,"differs"):
            render_catalog(joined,zhang_hall_dynamic_evidence=args)
        changed=copy.deepcopy(r)
        changed["conditional_native"][0]["methods"]["causal_temporal_fit"][
            "max_directed_progress"]=1.
        with self.assertRaisesRegex(ValueError,"overshoot"):
            p.validate(changed)

    @unittest.skipUnless(ACTUAL,"exact local result/PDF absent")
    def test_actual_link_and_tamper(self):
        result=Path(os.environ["OEAL_ZHANG_HALL_DYNAMIC_RESULT"]).absolute()
        pdf=Path(os.environ["OEAL_ZHANG_HALL_DYNAMIC_PDF"]).absolute()
        with tempfile.TemporaryDirectory() as d:
            td=Path(d).resolve()
            bad=td/"wrong.json"
            bad.write_bytes(result.read_bytes()+b" ")
            link=td/"linked.json"
            link.symlink_to(result)
            for x in (bad,link,td/"missing"):
                with self.assertRaises(ValueError):
                    p.load_zhang_hall_dynamic_projection(x,p.RESULT_SHA,pdf,*rows())
            badpdf=td/"wrong.pdf"
            badpdf.write_bytes(pdf.read_bytes()[:-1]+b"x")
            linkpdf=td/"linked.pdf"
            linkpdf.symlink_to(pdf)
            for x in (badpdf,linkpdf,td/"missing.pdf"):
                with self.assertRaises(ValueError):
                    p.load_zhang_hall_dynamic_projection(result,p.RESULT_SHA,x,*rows())

    @unittest.skipUnless(ACTUAL and os.getenv("OEAL_ZHANG_HALL_DYNAMIC_OLD"),
                         "reviewed old Hall pane absent")
    def test_actual_prior_pane_coexists(self):
        result=Path(os.environ["OEAL_ZHANG_HALL_DYNAMIC_RESULT"]).absolute()
        pdf=Path(os.environ["OEAL_ZHANG_HALL_DYNAMIC_PDF"]).absolute()
        old=Path(os.environ["OEAL_ZHANG_HALL_DYNAMIC_OLD"]).absolute()
        previous=render_local_zhang_hall(load_zhang_hall_projection(
            old,REVIEWED_RESULT_SHA,pdf,rows()[0]))
        c=catalog(doi=p.DOI)
        opts=dict(zhang_hall_evidence=(old,REVIEWED_RESULT_SHA,pdf))
        before=render_catalog(c,**opts)
        after=render_catalog(c,**opts,zhang_hall_dynamic_evidence=(result,p.RESULT_SHA,pdf))
        self.assertIn(previous,before)
        self.assertIn(previous,after)
        self.assertEqual(after.count('data-local-evidence="zhang-hall-dynamic-aperture"'),1)

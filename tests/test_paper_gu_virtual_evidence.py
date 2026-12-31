"""Exact Gu virtual-vector aggregate and optional append guards."""
import copy
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from oeal.paper_experiments import catalog, load_manifest
from tools.workbench import paper_gu_virtual_evidence as p
from tools.workbench.paper_experiments import render_catalog


def rows():
    return (catalog(doi=p.DOI)["entries"][0],
            next(a for a in load_manifest()["entries"] if a["doi"]==p.DOI))


ACTUAL=os.getenv("OEAL_GU_VIRTUAL_RESULT") and os.getenv("OEAL_GU_VIRTUAL_PDF")


class GuVirtualPanelTests(unittest.TestCase):
    def test_default_and_canonical_rejections(self):
        row,raw=rows()
        c=catalog(doi=p.DOI)
        self.assertNotIn("gu-virtual-vector",render_catalog(c))
        for bad_row,bad_raw in ((dict(row,queue_match="not_in_queue"),raw),
                                (dict(row,remaining_gate="fabricated"),raw),
                                (row,dict(raw,remaining_gate="fabricated"))):
            with self.assertRaisesRegex(ValueError,"canonical Gu"):
                p.load_gu_virtual_projection("missing",p.RESULT_SHA,"missing",bad_row,bad_raw)
        with self.assertRaisesRegex(ValueError,"reviewed"):
            p.load_gu_virtual_projection("missing","0"*64,"missing",row,raw)
        with self.assertRaisesRegex(ValueError,"requires result"):
            render_catalog(c,gu_virtual_evidence=("missing",p.RESULT_SHA))
        with self.assertRaisesRegex(ValueError,"canonical frontier"):
            render_catalog(catalog(doi="10.1109/tte.2025.3619989"),
                           gu_virtual_evidence=("missing",p.RESULT_SHA,"missing"))

    @unittest.skipUnless(ACTUAL,"reviewed exact local PDF and aggregate absent")
    def test_actual_hash_only_and_join(self):
        result=Path(os.environ["OEAL_GU_VIRTUAL_RESULT"]).absolute()
        pdf=Path(os.environ["OEAL_GU_VIRTUAL_PDF"]).absolute()
        args=(result,p.RESULT_SHA,pdf)
        r=p.load_gu_virtual_projection(*args,*rows())
        s=p.render_local_gu_virtual(r)
        for term in ("588","372","138","48","142","100V","0.8A","1260","432",
                     "6.07","1.09e-06","0.003009","未复现","25 kHz","不解析源文本",p.RESULT_SHA):
            self.assertIn(term,s)
        for term in (str(result),str(pdf),"<img","<script","<svg","file://","data:image"):
            self.assertNotIn(term,s)
        c=catalog(doi=p.DOI)
        with patch("benchmarks.gu_virtual_vector_scope.run",side_effect=AssertionError("run")), \
             patch("benchmarks.gu_virtual_vector_scope.verify_source",
                   side_effect=AssertionError("source parser")):
            page=render_catalog(c,gu_virtual_evidence=args)
            self.assertIn(s,page)
            self.assertEqual(page.count('data-local-evidence="gu-virtual-vector"'),1)
        joined=copy.deepcopy(c)
        joined["queue_sha256"]="a"*64
        joined["entries"][0].update(queue_match="matched",queue_metadata=dict(
            doi=p.DOI,title="Metadata only",year=2026,evidence_level="metadata_only"))
        self.assertIn(s,render_catalog(joined,gu_virtual_evidence=args))
        joined["entries"][0]["remaining_gate"]="fabricated"
        with self.assertRaisesRegex(ValueError,"differs"):
            render_catalog(joined,gu_virtual_evidence=args)
        changed=copy.deepcopy(r)
        changed["virtual_search"]["cases"][1]["physical_argmin_misses"]=0
        with self.assertRaisesRegex(ValueError,"counts"):
            p.validate(changed)

    @unittest.skipUnless(ACTUAL,"reviewed exact local PDF and aggregate absent")
    def test_actual_tampered_files(self):
        result=Path(os.environ["OEAL_GU_VIRTUAL_RESULT"]).absolute()
        pdf=Path(os.environ["OEAL_GU_VIRTUAL_PDF"]).absolute()
        with tempfile.TemporaryDirectory() as d:
            td=Path(d).resolve()
            bad=td/"wrong.json"
            bad.write_bytes(result.read_bytes()+b" ")
            link=td/"linked.json"
            link.symlink_to(result)
            for x in (bad,link,td/"missing"):
                with self.assertRaises(ValueError):
                    p.load_gu_virtual_projection(x,p.RESULT_SHA,pdf,*rows())
            badpdf=td/"wrong.pdf"
            badpdf.write_bytes(pdf.read_bytes()[:-1]+b"x")
            linkpdf=td/"linked.pdf"
            linkpdf.symlink_to(pdf)
            for x in (badpdf,linkpdf,td/"missing.pdf"):
                with self.assertRaises(ValueError):
                    p.load_gu_virtual_projection(result,p.RESULT_SHA,x,*rows())

    @unittest.skipUnless(ACTUAL and os.getenv("OEAL_GU_VIRTUAL_OLD"),
                         "reviewed old Gu gain pane absent")
    def test_actual_old_pane_coexists(self):
        result=Path(os.environ["OEAL_GU_VIRTUAL_RESULT"]).absolute()
        pdf=Path(os.environ["OEAL_GU_VIRTUAL_PDF"]).absolute()
        old=Path(os.environ["OEAL_GU_VIRTUAL_OLD"]).absolute()
        c=catalog(doi=p.DOI)
        opts=dict(gu_adaptive_gain_evidence=old)
        before=render_catalog(c,**opts)
        after=render_catalog(c,**opts,gu_virtual_evidence=(result,p.RESULT_SHA,pdf))
        self.assertEqual(after.count('id="local-gu-adaptive-gain"'),1)
        self.assertEqual(after.count('data-local-evidence="gu-virtual-vector"'),1)
        a=before.index('<section id="local-gu-adaptive-gain"')
        b=before.index("</section>",a)+len("</section>")
        self.assertIn(before[a:b],after)

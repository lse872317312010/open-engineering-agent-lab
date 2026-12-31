"""Private fixed24 Wrobel aggregate panel with exact source and append-only route."""
import copy
import hashlib
import os
import re
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from benchmarks.paper_inventory import inventory
from oeal.paper_experiments import catalog, load_manifest
from tools.workbench import paper_wrobel_observer_noise_evidence as m
from tools.workbench.paper_experiments import render_catalog

RESULT=os.getenv("OEAL_WROBEL_NOISE_RESULT")
PDF=os.getenv("OEAL_WROBEL_NOISE_PDF")


def rows():
    return (next(r for r in load_manifest()["entries"] if r["doi"]==m.DOI),
            catalog(doi=m.DOI)["entries"][0],
            next(r for r in inventory()[0] if r["doi"]==m.DOI))


class WrobelNoisePanel(unittest.TestCase):
    def test_negative(self):
        for i in range(3):
            a=list(rows())
            a[i]=dict(a[i],forged=True)
            with self.assertRaisesRegex(ValueError,"canonical"):
                m.load_wrobel_observer_noise_projection("missing",m.RESULT_SHA,"missing",*a)
        with self.assertRaisesRegex(ValueError,"reviewed"):
            m.load_wrobel_observer_noise_projection("missing","0"*64,"missing",*rows())
        with self.assertRaises(ValueError):
            render_catalog(catalog(),include_historical=True,wrobel_observer_noise_evidence=("bad",))

    @unittest.skipUnless(RESULT and PDF,"exact private result and source required")
    def test_actual(self):
        doc=catalog()
        original=copy.deepcopy(doc)
        option=dict(wrobel_observer_noise_evidence=(RESULT,m.RESULT_SHA,PDF))
        baseline=render_catalog(doc,include_historical=True,frontier_evidence_index=True)
        with patch("benchmarks.wrobel_observer_noise_transfer.run",side_effect=AssertionError):
            fragment=m.render_local_wrobel_observer_noise(
                m.load_wrobel_observer_noise_projection(RESULT,m.RESULT_SHA,PDF,*rows()))
            after=render_catalog(doc,include_historical=True,frontier_evidence_index=True,**option)
        self.assertEqual(doc,original)
        self.assertEqual(after.count(fragment),1)
        article=r"<article\b[^>]*>.*?</article>"
        self.assertEqual(re.findall(article,baseline,re.S),
                         re.findall(article,after.replace(fragment,""),re.S))
        self.assertEqual(after.count('data-frontier-scoped="1"'),0)
        self.assertEqual(after.count('data-frontier-unknown="1"'),546)
        self.assertEqual(after.count('data-historical-gate="'),240)
        for token in ("p120仅条件假设","448原生RK4","4032编译","固定共权重 [.2,.5,.3]",
                      "38.388644","5.663631","不延迟物理速度","四门槛不变"):
            self.assertIn(token,fragment)
        for token in (RESULT,PDF,"<script","<img","<svg"):
            self.assertNotIn(token,fragment)
        joined=copy.deepcopy(doc)
        joined["queue_sha256"]="a"*64
        for row in joined["entries"]:
            row["queue_match"]="not_in_queue"
        match=next(r for r in joined["entries"] if r["doi"]==m.DOI)
        match.update(queue_match="matched",queue_metadata=dict(
            doi=m.DOI,title="Metadata only",year=2025,evidence_level="metadata_only"))
        self.assertIn(fragment,render_catalog(joined,include_historical=True,**option))
        match["remaining_gate"]="forged"
        with self.assertRaisesRegex(ValueError,"differs"):
            render_catalog(joined,include_historical=True,**option)
        with tempfile.TemporaryDirectory() as td:
            for i,source in enumerate((RESULT,PDF)):
                p=Path(td).resolve()/f"altered-{i}"
                old=hashlib.sha256(Path(source).read_bytes()).hexdigest()
                b=bytearray(Path(source).read_bytes())
                b[len(b)//2]^=1
                p.write_bytes(b)
                link=p.with_name(f"alias-{i}")
                link.symlink_to(Path(source).absolute())
                for value in (p,link):
                    args=[RESULT,m.RESULT_SHA,PDF]
                    args[(0,2)[i]]=value
                    with self.assertRaises(ValueError):
                        m.load_wrobel_observer_noise_projection(*args,*rows())
                self.assertEqual(hashlib.sha256(Path(source).read_bytes()).hexdigest(),old)

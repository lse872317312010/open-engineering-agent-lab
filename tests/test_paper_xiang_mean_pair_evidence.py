"""Exact private Xiang panel route, identity and non-replay controls."""

import copy
import json
import os
import re
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from benchmarks.paper_inventory import inventory
from oeal.paper_experiments import catalog, load_manifest
from tools.workbench import paper_xiang_mean_pair_evidence as m
from tools.workbench.paper_experiments import render_catalog


def rows():
    return (
        next(x for x in inventory()[0] if x["doi"]==m.DOI),
        next(x for x in load_manifest()["entries"] if x["doi"]==m.DOI),
        catalog(doi=m.DOI)["entries"][0],
    )


class XiangMeanPairPanelTest(unittest.TestCase):
    def test_identity(self):
        for i in range(3):
            a=list(rows())
            a[i]=dict(a[i],forged=True)
            with self.assertRaisesRegex(ValueError,"canonical"):
                m.load_xiang_mean_pair_projection("missing",m.RESULT_SHA,"missing",*a)
        with self.assertRaisesRegex(ValueError,"reviewed"):
            m.load_xiang_mean_pair_projection("missing","0"*64,"missing",*rows())
        with self.assertRaises(ValueError):
            render_catalog(catalog(),xiang_mean_pair_evidence=("missing",))

    @unittest.skipUnless(os.getenv("OEAL_XIANG_MEAN_RESULT"),"private exact aggregate absent")
    def test_actual(self):
        p=Path(os.environ["OEAL_XIANG_MEAN_RESULT"]).absolute()
        pdf=Path(os.environ["OEAL_XIANG_MEAN_PDF"]).absolute()
        d=catalog()
        orig=copy.deepcopy(d)
        before=render_catalog(d,include_historical=True)
        opts=dict(xiang_mean_pair_evidence=(p,m.RESULT_SHA,pdf))
        with (
            patch("benchmarks.xiang_mean_pair_scope.run",side_effect=AssertionError),
            patch("benchmarks.xiang_vector_source_measurement.checked_source",side_effect=AssertionError),
        ):
            s=m.render_local_xiang_mean_pair(
                m.load_xiang_mean_pair_projection(p,m.RESULT_SHA,pdf,*rows())
            )
            after=render_catalog(d,include_historical=True,**opts)
        self.assertEqual(orig,d)
        self.assertEqual(after.count("xiang-mean-pair"),1)
        article=r"<article\b[^>]*>.*?</article>"
        self.assertEqual(re.findall(article,after.replace(s,""),re.S),
                         re.findall(article,before,re.S))
        for phrase in ("不是编码器阶段实际Park角","不是作者原始样本均值",
                       "L两段窄守界不重叠，宽守界均重叠","1.458–2.479µs",
                       "不估计实际延迟","502.655V","10个新的连续正弦100µs",
                       "2.080543","2.161086","保持历史四门槛"):
            self.assertIn(phrase,s)
        for x in (str(p),str(pdf),"<img","<svg","<script"):
            self.assertNotIn(x,s)
        joined=copy.deepcopy(d)
        joined["queue_sha256"]="a"*64
        for r in joined["entries"]:
            r["queue_match"]="not_in_queue"
        row=next(r for r in joined["entries"] if r["doi"]==m.DOI)
        row.update(queue_match="matched",queue_metadata=dict(
            doi=m.DOI,title="Metadata only",year=2026,evidence_level="metadata_only"
        ))
        self.assertIn(s,render_catalog(joined,include_historical=True,**opts))
        row["remaining_gate"]="forged"
        with self.assertRaisesRegex(ValueError,"differs"):
            render_catalog(joined,include_historical=True,**opts)
        r=json.loads(p.read_bytes())
        r["hardware_acceptance"]=True
        with self.assertRaises(ValueError):
            m._aggregate(r)
        with tempfile.TemporaryDirectory() as td:
            root=Path(td).resolve()
            bad=root/"bad.pdf"
            bad.write_bytes(pdf.read_bytes()[:-1]+b"x")
            link=root/"alias.pdf"
            link.symlink_to(pdf)
            altered=root/"bad.json"
            altered.write_bytes(p.read_bytes()+b" ")
            for a,b in ((p,bad),(p,link),(altered,pdf)):
                with self.assertRaises(ValueError):
                    m.load_xiang_mean_pair_projection(a,m.RESULT_SHA,b,*rows())

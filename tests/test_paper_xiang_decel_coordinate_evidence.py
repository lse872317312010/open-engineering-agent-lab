"""Private source/native/diagnostic Xiang route, no replay."""
import copy
import hashlib
import os
import re
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from oeal.paper_experiments import catalog, load_manifest
from tools.workbench import paper_xiang_decel_coordinate_evidence as m
from tools.workbench.paper_experiments import render_catalog

RESULT = os.getenv("OEAL_XIANG_DECEL_RESULT")
PDF = os.getenv("OEAL_XIANG_DECEL_PDF")


def rows():
    return (next(r for r in load_manifest()["entries"] if r["doi"] == m.DOI),
            catalog(doi=m.DOI)["entries"][0])


class XiangDecelPanel(unittest.TestCase):
    def test_negative(self):
        for i in range(2):
            a=list(rows())
            a[i]=dict(a[i],forged=True)
            with self.assertRaisesRegex(ValueError,"canonical"):
                m.load_xiang_decel_coordinate_projection("missing",m.RESULT_SHA,"missing",*a)
        with self.assertRaisesRegex(ValueError,"reviewed"):
            m.load_xiang_decel_coordinate_projection("missing","0"*64,"missing",*rows())
        with self.assertRaises(ValueError):
            render_catalog(catalog(),xiang_decel_coordinate_evidence=("missing",))

    @unittest.skipUnless(RESULT and PDF, "actual reviewed aggregate and exact PDF required")
    def test_actual(self):
        doc=catalog()
        original=copy.deepcopy(doc)
        option=dict(xiang_decel_coordinate_evidence=(RESULT,m.RESULT_SHA,PDF))
        baseline=render_catalog(doc,include_historical=True)
        with patch("benchmarks.xiang_decel_coordinate_scope.run",side_effect=AssertionError):
            fragment=m.render_local_xiang_decel_coordinate(
                m.load_xiang_decel_coordinate_projection(RESULT,m.RESULT_SHA,PDF,*rows()))
            after=render_catalog(doc,include_historical=True,**option)
            indexed=render_catalog(doc,include_historical=True,frontier_evidence_index=True,
                                   **option)
        self.assertEqual(doc,original)
        self.assertEqual(after.count(fragment),1)
        article=r"<article\b[^>]*>.*?</article>"
        self.assertEqual(re.findall(article,after.replace(fragment,""),re.S),
                         re.findall(article,baseline,re.S))
        index=r'<section class="panel" aria-label="前沿按论文核验范围"[^>]*>.*?</section>'
        self.assertEqual(re.sub(index,"",indexed,flags=re.S),after)
        self.assertEqual(indexed.count('data-frontier-scoped="1"'),3)
        self.assertEqual(indexed.count('data-frontier-unknown="1"'),543)
        self.assertEqual(indexed.count('data-historical-gate="'),240)
        row=re.search(rf'<tr data-frontier-index-doi="{re.escape(m.DOI)}">(.*?)</tr>',indexed)
        self.assertIsNotNone(row)
        cells=dict(re.findall(r'<td data-frontier-dimension="([^"]+)">(.*?)</td>',row.group(1)))
        for d in ("source","native","diagnostic"):
            self.assertIn('data-frontier-scoped="1"',cells[d])
        for d in ("algorithm","publication","hardware"):
            self.assertIn('data-frontier-unknown="1"',cells[d])
        for token in ("12.614131","4.596244","图形区间都重叠","相对角总变差",
                      "109","1500°","13.580s","600次原生RK4","非作者驱动器","93.176147"):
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
        self.assertIn(fragment,render_catalog(joined,**option))
        match["remaining_gate"]="forged"
        with self.assertRaisesRegex(ValueError,"differs"):
            render_catalog(joined,**option)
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
                        m.load_xiang_decel_coordinate_projection(*args,*rows())
                self.assertEqual(hashlib.sha256(Path(source).read_bytes()).hexdigest(),old)

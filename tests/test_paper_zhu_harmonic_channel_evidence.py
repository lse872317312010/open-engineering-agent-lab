"""Exact private Zhu frontier panel route without replay."""

import copy
import json
import os
import re
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from oeal.paper_experiments import catalog, load_manifest
from tools.workbench import paper_zhu_harmonic_channel_evidence as m
from tools.workbench.paper_experiments import render_catalog


def rows():
    return (
        next(r for r in load_manifest()["entries"] if r["doi"]==m.DOI),
        catalog(doi=m.DOI)["entries"][0],
    )


class ZhuHarmonicPanel(unittest.TestCase):
    def test_negative(self):
        for i in range(2):
            a=list(rows())
            a[i]=dict(a[i],forged=True)
            with self.assertRaisesRegex(ValueError,"canonical"):
                m.load_zhu_harmonic_channel_projection("missing",m.RESULT_SHA,*a)
        with self.assertRaisesRegex(ValueError,"reviewed"):
            m.load_zhu_harmonic_channel_projection("missing","0"*64,*rows())
        with self.assertRaises(ValueError):
            render_catalog(catalog(),zhu_harmonic_channel_evidence=("missing",))

    @unittest.skipUnless(os.getenv("OEAL_ZHU_CHANNEL_JSON"),"private aggregate absent")
    def test_actual(self):
        p=Path(os.environ["OEAL_ZHU_CHANNEL_JSON"]).absolute()
        d=catalog()
        old=copy.deepcopy(d)
        before=render_catalog(d,include_historical=True)
        opts=dict(zhu_harmonic_channel_evidence=(p,m.RESULT_SHA))
        with (
            patch("benchmarks.zhu_harmonic_channel.run",side_effect=AssertionError),
            patch("benchmarks.frontier_zhu_harmonic.run_case",side_effect=AssertionError),
        ):
            s=m.render_local_zhu_harmonic_channel(
                m.load_zhu_harmonic_channel_projection(p,m.RESULT_SHA,*rows())
            )
            after=render_catalog(d,include_historical=True,**opts)
            indexed=render_catalog(d,include_historical=True,frontier_evidence_index=True,**opts)
            empty=render_catalog(d,include_historical=True,frontier_evidence_index=True)
        def index_rows(html):
            return {re.search(r'data-frontier-index-doi="([^"]+)"', row).group(1): row
                    for row in re.findall(r'<tr data-frontier-index-doi="[^"]+">.*?</tr>',
                                          html,re.S)}
        ir, er = index_rows(indexed), index_rows(empty)
        self.assertEqual(len(ir),91)
        self.assertEqual({key for key in er if er[key]!=ir[key]},{m.DOI})
        cells=dict(re.findall(r'<td data-frontier-dimension="([^"]+)">(.*?)</td>',
                              ir[m.DOI],re.S))
        self.assertEqual(set(cells),{"source","algorithm","native","diagnostic",
                                     "publication","hardware"})
        self.assertEqual(indexed.count('data-frontier-scoped="1"'),2)
        self.assertEqual(indexed.count('data-frontier-unknown="1"'),544)
        for key in ("algorithm","diagnostic"):
            self.assertIn('data-frontier-scoped="1"',cells[key])
        for key in ("source","native","publication","hardware"):
            self.assertIn('data-frontier-unknown="1"',cells[key])
        self.assertIn("非ADALINE在线适应",cells["algorithm"])
        self.assertIn("歧义不证明失稳",cells["diagnostic"])
        self.assertIn(s,indexed)
        self.assertEqual(d,old)
        self.assertEqual(after.count("zhu-harmonic-channel"),1)
        article=r"<article\b[^>]*>.*?</article>"
        self.assertEqual(re.findall(article,after.replace(s,""),re.S),
                         re.findall(article,before,re.S))
        for phrase in (
            "PDF二进制未取得","6组保护停止","未读取或重跑","减少81.8%","减少64.3%",
            "不等于本条件向量RMS","Rayleigh商≥1","歧义不证明失稳","9次新的原生单保持/36 RK4步",
            "不是符号反转","未证明既有低速变差原因","2.706543/0.451091V","保持历史四门槛",
        ):
            self.assertIn(phrase,s)
        self.assertNotIn(str(p),s)
        self.assertNotIn("<script",s)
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
            a=Path(td).resolve()/"altered.json"
            a.write_bytes(p.read_bytes()+b" ")
            link=a.with_name("alias.json")
            link.symlink_to(p)
            for v in (a,link):
                with self.assertRaises(ValueError):
                    m.load_zhu_harmonic_channel_projection(v,m.RESULT_SHA,*rows())

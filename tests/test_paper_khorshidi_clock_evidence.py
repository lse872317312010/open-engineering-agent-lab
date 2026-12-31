"""Exact private Khorshidi panel, source guards and no data replay."""

import copy
import json
import os
import re
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from oeal.paper_experiments import catalog, load_manifest
from tools.workbench import paper_khorshidi_clock_evidence as m
from tools.workbench.paper_experiments import render_catalog


def rows():
    return (
        next(x for x in load_manifest()["entries"] if x["doi"]==m.DOI),
        catalog(doi=m.DOI)["entries"][0],
    )


class KhorshidiClockPanel(unittest.TestCase):
    def test_identity(self):
        for i in range(2):
            a=list(rows())
            a[i]=dict(a[i],forged=True)
            with self.assertRaisesRegex(ValueError,"canonical"):
                m.load_khorshidi_clock_projection("missing",m.RESULT_SHA,"missing",*a)
        with self.assertRaisesRegex(ValueError,"reviewed"):
            m.load_khorshidi_clock_projection("missing","0"*64,"missing",*rows())
        with self.assertRaises(ValueError):
            render_catalog(catalog(),khorshidi_clock_evidence=("missing",))

    @unittest.skipUnless(os.getenv("OEAL_KHORSHIDI_CLOCK_JSON"),"exact aggregate required")
    def test_actual(self):
        p=Path(os.environ["OEAL_KHORSHIDI_CLOCK_JSON"]).absolute()
        root=Path(os.environ["OEAL_KHORSHIDI_CLOCK_SOURCE"]).absolute()
        d=catalog()
        old=copy.deepcopy(d)
        before=render_catalog(d,include_historical=True)
        opts=dict(khorshidi_clock_evidence=(p,m.RESULT_SHA,root))
        with (
            patch("benchmarks.khorshidi_joint_clock_holdout.run",side_effect=AssertionError),
            patch("benchmarks.frontier_khorshidi_spot_contact.render",side_effect=AssertionError),
            patch("benchmarks.frontier_khorshidi_spot_contact.read_array",side_effect=AssertionError),
        ):
            s=m.render_local_khorshidi_clock(
                m.load_khorshidi_clock_projection(p,m.RESULT_SHA,root,*rows())
            )
            after=render_catalog(d,include_historical=True,**opts)
        article=r"<article\b[^>]*>.*?</article>"
        self.assertEqual(re.findall(article,after.replace(s,""),re.S),
                         re.findall(article,before,re.S))
        self.assertEqual(after.count("khorshidi-joint-clock"),1)
        self.assertEqual(d,old)
        for phrase in (
            "真实时间戳、轨迹边界","非独立试验或作者留出轨迹","各块单独离线假设",
            "12个中心/梯形比较全部变差","6个前向左端改善","1.466468","1.540381",
            "43.588057","47.258005","不能证明连续性","保持历史四门槛",
        ):
            self.assertIn(phrase,s)
        for phrase in (str(p),str(root),"spot_robot_q.dat","<img","<svg","<script"):
            self.assertNotIn(phrase,s)
        joined=copy.deepcopy(d)
        joined["queue_sha256"]="a"*64
        for r in joined["entries"]:
            r["queue_match"]="not_in_queue"
        row=next(r for r in joined["entries"] if r["doi"]==m.DOI)
        row.update(queue_match="matched",queue_metadata=dict(
            doi=m.DOI,title="Metadata only",year=2025,evidence_level="metadata_only"
        ))
        self.assertIn(s,render_catalog(joined,include_historical=True,**opts))
        row["remaining_gate"]="forged"
        with self.assertRaisesRegex(ValueError,"differs"):
            render_catalog(joined,include_historical=True,**opts)
        r=json.loads(p.read_bytes())
        r["actual_device_clock_inferred"]=True
        with self.assertRaises(ValueError):
            m._aggregate(r)
        with tempfile.TemporaryDirectory() as td:
            t=Path(td).resolve()
            bad=t/"bad.json"
            bad.write_bytes(p.read_bytes()+b" ")
            link=t/"alias"
            link.symlink_to(root,target_is_directory=True)
            for a,b in ((bad,root),(p,link),(p,t)):
                with self.assertRaises(ValueError):
                    m.load_khorshidi_clock_projection(a,m.RESULT_SHA,b,*rows())
            copied=t/"copy"
            shutil.copytree(root,copied)
            member=copied/"author/data/spot_robot_q.dat"
            original=(root/"author/data/spot_robot_q.dat").read_bytes()
            member.write_bytes(original[:-1]+bytes([original[-1]^1]))
            with self.assertRaisesRegex(ValueError,"member differs"):
                m.load_khorshidi_clock_projection(p,m.RESULT_SHA,copied,*rows())
            member.unlink()
            member.symlink_to(root/"author/data/spot_robot_q.dat")
            with self.assertRaisesRegex(ValueError,"linked"):
                m.load_khorshidi_clock_projection(p,m.RESULT_SHA,copied,*rows())

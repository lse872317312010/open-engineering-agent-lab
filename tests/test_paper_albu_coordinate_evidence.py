"""Private historical Albu evidence, with no replay on rendering."""

import json
import os
import re
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from oeal.paper_experiments import catalog, load_manifest
from tools.workbench import paper_albu_coordinate_evidence as m
from tools.workbench.paper_experiments import render_catalog


def rows():
    return (
        next(r for r in json.loads((m.ROOT/"docs/classic-paper-roster.json").read_text())["rows"]
             if r["id"] == "8.6"),
        next(r for r in load_manifest()["entries"] if r["doi"] == m.DOI),
        catalog(doi=m.DOI)["entries"][0],
    )


class AlbuCoordinatePanelTest(unittest.TestCase):
    def test_negative_identity(self):
        for i in range(3):
            a = list(rows())
            a[i] = dict(a[i], forged=True)
            with self.assertRaisesRegex(ValueError,"canonical"):
                m.load_albu_coordinate_projection("missing",m.RESULT_SHA,*a)
        with self.assertRaisesRegex(ValueError,"reviewed"):
            m.load_albu_coordinate_projection("missing","0"*64,*rows())
        with self.assertRaises(ValueError):
            render_catalog(catalog(), albu_coordinate_evidence=("missing",m.RESULT_SHA))
        with self.assertRaises(ValueError):
            render_catalog(
                catalog(), include_historical=True, albu_coordinate_evidence=("missing",)
            )

    @unittest.skipUnless(os.getenv("OEAL_ALBU_COORDINATE_JSON"),"private aggregate absent")
    def test_actual(self):
        p = Path(os.environ["OEAL_ALBU_COORDINATE_JSON"]).absolute()
        c = catalog()
        baseline = render_catalog(c, include_historical=True)
        with (
            patch("benchmarks.classic_albu_coordinate_margin.run", side_effect=AssertionError),
            patch("benchmarks.classic_albu_stiffness.run", side_effect=AssertionError),
        ):
            s = m.render_local_albu_coordinate(
                m.load_albu_coordinate_projection(p,m.RESULT_SHA,*rows())
            )
            after = render_catalog(
                c,include_historical=True,albu_coordinate_evidence=(p,m.RESULT_SHA)
            )
        article = r"<article\b[^>]*>.*?</article>"
        self.assertEqual(re.findall(article,after.replace(s,""),re.S),
                         re.findall(article,baseline,re.S))
        self.assertEqual(after.count("albu-coordinate-margin"),1)
        for phrase in ("未取得并核验期刊PDF字节","源归一化及指数未知","未读取或重跑",
                       "仅新静态数学15组","5.5197064W","无实际力臂识别"):
            self.assertIn(phrase,s)
        self.assertNotIn(str(p),s)
        self.assertNotIn("<script",s)
        with tempfile.TemporaryDirectory() as d:
            a = Path(d).resolve()/"altered.json"
            a.write_bytes(p.read_bytes()+b" ")
            alias = a.with_name("alias.json")
            alias.symlink_to(p)
            for v in (a,alias):
                with self.assertRaises(ValueError):
                    m.load_albu_coordinate_projection(v,m.RESULT_SHA,*rows())

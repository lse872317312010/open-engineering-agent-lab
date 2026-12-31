"""Private exact Leggate projection, canonical identity and empty-mask failure."""

import copy
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from oeal.paper_experiments import catalog, load_manifest
from tools.workbench import paper_leggate_common_evidence as m
from tools.workbench.paper_experiments import render_catalog


def rows():
    hist = next(
        x
        for x in json.loads((m.ROOT / "docs/classic-paper-roster.json").read_text())["rows"]
        if x["id"] == "1.3"
    )
    raw = next(x for x in load_manifest()["entries"] if x["doi"] == m.DOI)
    cat = catalog(doi=m.DOI)["entries"][0]
    return hist, raw, cat


class LeggateCommonPanel(unittest.TestCase):
    def test_wrong_identity_and_path(self):
        a, b, c = rows()
        with self.assertRaises(ValueError):
            m.load_leggate_common_projection("/not-present", "0" * 64, a, b, c)
        for i, field in enumerate(("title", "rights", "scope")):
            q = [copy.deepcopy(x) for x in (a, b, c)]
            q[i][field] = "forged"
            with self.assertRaises(ValueError):
                m.load_leggate_common_projection("/not-present", m.RESULT_SHA, *q)
        with tempfile.TemporaryDirectory() as td:
            p = Path(td).resolve() / "wrong.json"
            p.write_text("{}")
            with self.assertRaises(ValueError):
                m.load_leggate_common_projection(p, m.RESULT_SHA, a, b, c)
            alias = p.with_name("alias.json")
            alias.symlink_to(p)
            with self.assertRaises(ValueError):
                m.load_leggate_common_projection(alias, m.RESULT_SHA, a, b, c)

    @unittest.skipUnless(os.getenv("OEAL_LEGGATE_COMMON_JSON"), "exact local aggregate absent")
    def test_actual_private_projection(self):
        path = Path(os.environ["OEAL_LEGGATE_COMMON_JSON"]).absolute()
        a, b, c = rows()
        with patch(
            "benchmarks.leggate_common_support.report", side_effect=AssertionError("no replay")
        ):
            p = m.load_leggate_common_projection(path, m.RESULT_SHA, a, b, c)
            html = m.render_local_leggate_common(p)
            self.assertEqual(html.count('data-local-evidence="leggate-common-support"'), 1)
            self.assertIn("1282/3000", html)
            self.assertIn("10kHz/.57/.17", html)
            self.assertIn("null（空集）", html)
            self.assertIn("不是THD", html)
            self.assertNotIn(str(path), html)
            self.assertNotIn("<script", html)
            self.assertNotIn("actual_rise_s", html)
            self.assertNotIn("actual_fall_s", html)
            self.assertEqual(p["cases"][6]["branches"][2]["common"]["projections"], None)
            r = json.loads(path.read_text())
            r["cases"][6]["branches"][0]["common"]["projections"] = []
            with self.assertRaises(ValueError):
                m._aggregate(r)

    @unittest.skipUnless(os.getenv("OEAL_LEGGATE_COMMON_JSON"), "exact local aggregate absent")
    def test_route_and_default(self):
        path = Path(os.environ["OEAL_LEGGATE_COMMON_JSON"]).absolute()
        document = catalog()
        old = render_catalog(document, include_historical=True)
        with patch(
            "benchmarks.leggate_common_support.report", side_effect=AssertionError("no replay")
        ):
            new = render_catalog(
                document, include_historical=True, leggate_common_evidence=(path, m.RESULT_SHA)
            )
        self.assertNotIn('data-local-evidence="leggate-common-support"', old)
        self.assertEqual(new.count('data-local-evidence="leggate-common-support"'), 1)
        self.assertIn("空集，不计算", new)
        self.assertEqual(old, render_catalog(document, include_historical=True))
        with self.assertRaises(ValueError):
            render_catalog(document, leggate_common_evidence=(path, m.RESULT_SHA))
        with self.assertRaises(ValueError):
            render_catalog(document, include_historical=True, leggate_common_evidence=(path,))
        with self.assertRaises(ValueError):
            render_catalog(
                document, include_historical=True, leggate_common_evidence=(path, "0" * 64)
            )

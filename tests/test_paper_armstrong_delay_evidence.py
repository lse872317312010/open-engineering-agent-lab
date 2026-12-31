"""Private exact historical-only Armstrong panel; no old or new simulation on render."""

import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from oeal.paper_experiments import catalog
from tools.workbench import paper_armstrong_delay_evidence as m
from tools.workbench.paper_experiments import render_catalog


def row():
    return next(
        x
        for x in json.loads((m.ROOT / "docs/classic-paper-roster.json").read_text())["rows"]
        if x["id"] == "6.3"
    )


class ArmstrongPanel(unittest.TestCase):
    def test_identity_negatives(self):
        h = row()
        with self.assertRaises(ValueError):
            m.load_armstrong_delay_projection("/missing", "0" * 64, h)
        with self.assertRaises(ValueError):
            m.load_armstrong_delay_projection("/missing", m.RESULT_SHA, dict(h, title="forged"))
        with tempfile.TemporaryDirectory() as d:
            p = Path(d).resolve() / "wrong.json"
            p.write_text("{}")
            with self.assertRaises(ValueError):
                m.load_armstrong_delay_projection(p, m.RESULT_SHA, h)
            alias = p.with_name("alias.json")
            alias.symlink_to(p)
            with self.assertRaises(ValueError):
                m.load_armstrong_delay_projection(alias, m.RESULT_SHA, h)
        with patch.object(m, "catalog", return_value={"entries": [{"doi": m.DOI}]}):
            with self.assertRaises(ValueError):
                m.load_armstrong_delay_projection("/missing", m.RESULT_SHA, h)

    @unittest.skipUnless(os.getenv("OEAL_ARMSTRONG_DELAY_JSON"), "exact local aggregate absent")
    def test_actual_and_route(self):
        p = Path(os.environ["OEAL_ARMSTRONG_DELAY_JSON"]).absolute()
        c = catalog()
        baseline = render_catalog(c, include_historical=True)
        with (
            patch(
                "benchmarks.armstrong_delay_identifiability.report",
                side_effect=AssertionError("no replay"),
            ),
            patch(
                "benchmarks.classic_armstrong_delay.check",
                side_effect=AssertionError("no old replay"),
            ),
        ):
            result = m.load_armstrong_delay_projection(p, m.RESULT_SHA, row())
            panel = m.render_local_armstrong_delay(result)
            html = render_catalog(
                c, include_historical=True, armstrong_delay_evidence=(p, m.RESULT_SHA)
            )
        self.assertIn(panel, html)
        self.assertIn("本次未读取或重跑", panel)
        self.assertIn("43,200", panel)
        self.assertIn("64次新的静态编译运算", panel)
        self.assertNotIn(str(p), panel)
        self.assertNotIn('data-local-evidence="armstrong-delay-identifiability"', baseline)
        self.assertEqual(baseline, render_catalog(c, include_historical=True))
        with self.assertRaises(ValueError):
            render_catalog(c, armstrong_delay_evidence=(p, m.RESULT_SHA))
        with self.assertRaises(ValueError):
            render_catalog(c, include_historical=True, armstrong_delay_evidence=(p,))
        with self.assertRaises(ValueError):
            render_catalog(c, include_historical=True, armstrong_delay_evidence=(p, "0" * 64))
        r = json.loads(p.read_text())
        r["historical_receipt_loaded"] = True
        with self.assertRaises(ValueError):
            m._aggregate(r)

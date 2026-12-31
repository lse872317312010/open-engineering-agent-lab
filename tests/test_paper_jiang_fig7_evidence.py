"""Jiang private Fig7 aggregate, exact historical card and old scopes."""

import copy
import json
import os
import re
import tempfile
import unittest
from pathlib import Path

from benchmarks.paper_inventory import inventory
from oeal.paper_experiments import catalog, load_manifest
from tools.workbench import paper_jiang_fig7_evidence as panel
from tools.workbench.paper_experiments import render_catalog


def rows():
    return (
        next(r for r in inventory()[0] if r["doi"] == panel.DOI),
        catalog(doi=panel.DOI)["entries"][0],
        next(r for r in load_manifest()["entries"] if r["doi"] == panel.DOI),
    )


class JiangFig7PanelTests(unittest.TestCase):
    def test_canonical(self):
        for i in range(3):
            a = list(rows())
            a[i] = dict(a[i], forged=True)
            with self.assertRaisesRegex(ValueError, "canonical"):
                panel.load_jiang_fig7_projection("missing", panel.RESULT_SHA, "missing", *a)
        with self.assertRaisesRegex(ValueError, "reviewed"):
            panel.load_jiang_fig7_projection("missing", "0" * 64, "missing", *rows())
        doc = catalog()
        self.assertNotIn("jiang-fig7-forecast", render_catalog(doc))
        opts = dict(jiang_fig7_evidence=("missing", "0" * 64, "missing"))
        with self.assertRaisesRegex(ValueError, "historical inventory"):
            render_catalog(doc, **opts)
        with self.assertRaisesRegex(ValueError, "reviewed Jiang"):
            render_catalog(doc, include_historical=True, **opts)

    @unittest.skipUnless(
        os.getenv("OEAL_JIANG_FIG7_RESULT") and os.getenv("OEAL_JIANG_FIG7_PDF"),
        "private exact source and aggregate absent",
    )
    def test_actual_historical_and_typed_scope(self):
        result = Path(os.environ["OEAL_JIANG_FIG7_RESULT"]).absolute()
        source = Path(os.environ["OEAL_JIANG_FIG7_PDF"]).absolute()
        p = panel.load_jiang_fig7_projection(result, panel.RESULT_SHA, source, *rows())
        s = panel.render_local_jiang_fig7(p)
        for phrase in (
            "无可见线段",
            "54个未限幅",
            "50个准入",
            "128步RK4",
            "8.351e-11",
            "条件最小DC母线V",
            "不是端子电压",
            "496.989860",
            "17.092980",
            "6/28",
            "22/28",
            "12/24",
            "14/24",
            "20/24",
            "-3.265286/-1.616990",
            "-0.136031/0.026286",
            "保持历史四门槛不变",
        ):
            self.assertIn(phrase, s)
        for phrase in (str(result), str(source), "<img", "<svg", "<script"):
            self.assertNotIn(phrase, s)
        doc = catalog()
        original = copy.deepcopy(doc)
        opts = dict(jiang_fig7_evidence=(result, panel.RESULT_SHA, source))
        before = render_catalog(doc, include_historical=True)
        after = render_catalog(doc, include_historical=True, **opts)
        self.assertEqual(after.count("jiang-fig7-forecast"), 1)
        article = r"<article\b[^>]*>.*?</article>"
        self.assertEqual(
            re.findall(article, after.replace(s, ""), re.S), re.findall(article, before, re.S)
        )
        self.assertEqual(doc, original)
        joined = copy.deepcopy(doc)
        joined["queue_sha256"] = "a" * 64
        for row in joined["entries"]:
            row["queue_match"] = "not_in_queue"
        row = next(r for r in joined["entries"] if r["doi"] == panel.DOI)
        row.update(
            queue_match="matched",
            queue_metadata=dict(
                doi=panel.DOI, title="Metadata only", year=2025, evidence_level="metadata_only"
            ),
        )
        self.assertIn(s, render_catalog(joined, include_historical=True, **opts))
        self.assertEqual(row["queue_match"], "matched")
        row["remaining_gate"] = "forged"
        with self.assertRaisesRegex(ValueError, "differs"):
            render_catalog(joined, include_historical=True, **opts)
        for key in ("source_accepted", "original_closed_loop_accepted", "hardware_accepted"):
            r = json.loads(result.read_bytes())
            r[key] = True
            with self.assertRaises(ValueError):
                panel._aggregate(r)
        r = json.loads(result.read_bytes())
        r["conditional_rows"][0]["status"] = "conditional_native_single_hold"
        with self.assertRaises(ValueError):
            panel._aggregate(r)

    @unittest.skipUnless(
        os.getenv("OEAL_JIANG_FIG7_RESULT") and os.getenv("OEAL_JIANG_FIG7_PDF"),
        "private exact source and aggregate absent",
    )
    def test_tamper(self):
        result = Path(os.environ["OEAL_JIANG_FIG7_RESULT"]).absolute()
        source = Path(os.environ["OEAL_JIANG_FIG7_PDF"]).absolute()
        with tempfile.TemporaryDirectory() as td:
            root = Path(td).resolve()
            bad = root / "bad.pdf"
            bad.write_bytes(source.read_bytes()[:-1] + b"x")
            link = root / "link.pdf"
            link.symlink_to(source)
            altered = root / "altered.json"
            altered.write_bytes(result.read_bytes() + b" ")
            for a, b in (
                (altered, source),
                (result, bad),
                (result, link),
                (result, root / "missing"),
            ):
                with self.assertRaises(ValueError):
                    panel.load_jiang_fig7_projection(a, panel.RESULT_SHA, b, *rows())

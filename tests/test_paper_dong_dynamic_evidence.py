"""Private Dong evidence gates, no native replay."""

import copy
import os
import re
import tempfile
import unittest
from pathlib import Path

from benchmarks.paper_inventory import inventory
from oeal.paper_experiments import catalog, load_manifest
from tools.workbench import paper_dong_dynamic_evidence as panel
from tools.workbench.paper_experiments import render_catalog


def rows():
    return (
        next(r for r in inventory()[0] if r["doi"] == panel.DOI),
        catalog(doi=panel.DOI)["entries"][0],
        next(r for r in load_manifest()["entries"] if r["doi"] == panel.DOI),
    )


class DongDynamicPanelTest(unittest.TestCase):
    def test_identity(self):
        for i in range(3):
            a = list(rows())
            a[i] = dict(a[i], forged=True)
            with self.assertRaisesRegex(ValueError, "canonical"):
                panel.load_dong_dynamic_projection("missing", panel.RESULT_SHA, "missing", *a)
        with self.assertRaisesRegex(ValueError, "reviewed"):
            panel.load_dong_dynamic_projection("missing", "0" * 64, "missing", *rows())
        doc = catalog()
        self.assertNotIn("dong-dynamic-display", render_catalog(doc))
        with self.assertRaisesRegex(ValueError, "historical inventory"):
            render_catalog(doc, dong_dynamic_evidence=("missing", "0" * 64, "missing"))
        with self.assertRaisesRegex(ValueError, "reviewed Dong"):
            render_catalog(
                doc, include_historical=True, dong_dynamic_evidence=("missing", "0" * 64, "missing")
            )

    @unittest.skipUnless(os.getenv("OEAL_DONG_DYNAMIC_RESULT"), "private aggregate absent")
    def test_actual_and_tamper(self):
        result = Path(os.environ["OEAL_DONG_DYNAMIC_RESULT"]).absolute()
        source = Path(os.environ["OEAL_DONG_DYNAMIC_PDF"]).absolute()
        s = panel.render_local_dong_dynamic(
            panel.load_dong_dynamic_projection(result, panel.RESULT_SHA, source, *rows())
        )
        for v in (
            "宽阈值10%左删失", "不等于电磁转矩", "倒数并非实际控制频率",
            "8个不同首次矢量整拍保持", "64 RK4步", "6个局部漏选",
            "局部第二矢量与驻留没有执行", "保持历史四门槛", "4.195", "3.656/7.362",
        ):
            self.assertIn(v, s)
        doc = catalog()
        old = copy.deepcopy(doc)
        before = render_catalog(doc, include_historical=True)
        opt = dict(dong_dynamic_evidence=(result, panel.RESULT_SHA, source))
        after = render_catalog(doc, include_historical=True, **opt)
        article = r"<article\b[^>]*>.*?</article>"
        self.assertEqual(re.findall(article, after.replace(s, ""), re.S),
                         re.findall(article, before, re.S))
        self.assertEqual(doc, old)
        self.assertEqual(after.count("dong-dynamic-display"), 1)
        joined = copy.deepcopy(doc)
        joined["queue_sha256"] = "a" * 64
        for r in joined["entries"]:
            r["queue_match"] = "not_in_queue"
        row = next(r for r in joined["entries"] if r["doi"] == panel.DOI)
        row.update(queue_match="matched", queue_metadata=dict(
            doi=panel.DOI, title="Metadata only", year=2024, evidence_level="metadata_only"
        ))
        self.assertIn(s, render_catalog(joined, include_historical=True, **opt))
        row["remaining_gate"] = "forged"
        with self.assertRaisesRegex(ValueError, "differs"):
            render_catalog(joined, include_historical=True, **opt)
        for v in (str(result), str(source), "<img", "<svg", "<script"):
            self.assertNotIn(v, s)
        with tempfile.TemporaryDirectory() as td:
            t = Path(td).resolve()
            bad = t / "bad.pdf"
            bad.write_bytes(source.read_bytes()[:-1] + b"x")
            link = t / "link.pdf"
            link.symlink_to(source)
            altered = t / "bad.json"
            altered.write_bytes(result.read_bytes() + b" ")
            for a, b in ((altered, source), (result, bad), (result, link), (result, t/"missing")):
                with self.assertRaises(ValueError):
                    panel.load_dong_dynamic_projection(a, panel.RESULT_SHA, b, *rows())

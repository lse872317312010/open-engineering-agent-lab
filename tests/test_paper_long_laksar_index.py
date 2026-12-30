"""Selected static source evidence stays distinct from native scientific gates."""

import copy
import os
import re
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from oeal.paper_experiments import catalog
from tools.workbench import paper_laksar_fivephase_evidence as laksar
from tools.workbench import paper_long_regen_evidence as long
from tools.workbench.paper_experiments import render_catalog

UNKNOWN = "本次未加载相应核验凭证"
INDEX = r'<section class="panel" aria-label="前沿按论文核验范围"[^>]*>.*?</section>'
OPTIONS = (("long_evidence", long, "OEAL_INDEX_LONG_RESULT", "OEAL_INDEX_LONG_SOURCE"),
           ("laksar_evidence", laksar, "OEAL_INDEX_LAKSAR_RESULT", "OEAL_INDEX_LAKSAR_SOURCE"))


def cell(page, doi, dimension):
    row = re.search(rf'<tr data-frontier-index-doi="{re.escape(doi)}">(.*?)</tr>', page)
    if row is None:
        raise AssertionError("missing exact frontier row")
    match = re.search(rf'<td data-frontier-dimension="{dimension}">(.*?)</td>', row.group(1))
    if match is None:
        raise AssertionError("missing exact frontier dimension")
    return match.group(1)


class LongLaksarIndex(unittest.TestCase):
    def test_no_source_no_upgrade(self):
        with (
            patch.object(long, "load_long_regen_projection", side_effect=AssertionError("no IO")),
            patch.object(laksar, "load_laksar_fivephase_projection",
                         side_effect=AssertionError("no IO")),
        ):
            doc = catalog()
            page = render_catalog(doc, include_historical=True, frontier_evidence_index=True)
            base = render_catalog(doc, include_historical=True)
        self.assertEqual(page.count('data-frontier-index-doi="'), 91)
        self.assertEqual(page.count('data-frontier-unknown="1"'), 546)
        self.assertEqual(page.count('data-historical-gate="'), 240)
        self.assertEqual(re.sub(INDEX, "", page), base)
        self.assertNotIn('data-frontier-scoped="1"', page)

    def test_wrong_identity_and_partial(self):
        doc = catalog()
        for key, module, _, _ in OPTIONS:
            forged = copy.deepcopy(doc)
            next(r for r in forged["entries"] if r["doi"] == module.DOI)["gates"]["native"] = "pass"
            with self.assertRaisesRegex(ValueError, "differs"):
                render_catalog(forged, frontier_evidence_index=True, **{key: ("a", "b", "c")})
            with self.assertRaises(ValueError):
                render_catalog(doc, frontier_evidence_index=True, **{key: ("a",)})
            with self.assertRaisesRegex(ValueError, "reviewed"):
                render_catalog(doc, frontier_evidence_index=True, **{key: ("a", "0" * 64, "c")})
            other = next(r["doi"] for r in doc["entries"] if r["doi"] != module.DOI)
            with self.assertRaisesRegex(ValueError, "canonical"):
                render_catalog(catalog(doi=other), frontier_evidence_index=True,
                               **{key: ("a", "b", "c")})

    @unittest.skipUnless(
        all(os.getenv(k) and os.getenv(v) for _, _, k, v in OPTIONS),
        "exact existing two source datasets and reviewed aggregates required",
    )
    def test_actual_source_static_scope(self):
        doc = catalog()
        opts = {key: (os.environ[k], mod.REVIEWED_RESULT_SHA, os.environ[v])
                for key, mod, k, v in OPTIONS}
        before = render_catalog(doc, include_historical=True, **opts)
        page = render_catalog(doc, include_historical=True, frontier_evidence_index=True, **opts)
        self.assertEqual(re.sub(INDEX, "", page), before)
        self.assertEqual(page.count('data-frontier-index-doi="'), 91)
        self.assertEqual(page.count('data-historical-gate="'), 240)
        self.assertEqual(page.count('data-frontier-unknown="1"'), 542)
        self.assertEqual(page.count('data-frontier-scoped="1"'), 4)
        for _, mod, k, v in OPTIONS:
            for gate in ("algorithm", "native", "publication", "hardware"):
                self.assertIn(UNKNOWN, cell(page, mod.DOI, gate))
            self.assertIn(mod.REVIEWED_RESULT_SHA, cell(page, mod.DOI, "source"))
            self.assertNotIn(os.environ[k], page)
            self.assertNotIn(os.environ[v], page)
        self.assertIn("Zenodo v5 共 13", cell(page, long.DOI, "source"))
        self.assertIn("分析脚本 MIT", cell(page, long.DOI, "source"))
        self.assertIn("秩 4/5", cell(page, long.DOI, "diagnostic"))
        self.assertIn("28/12/5", cell(page, long.DOI, "diagnostic"))
        self.assertIn("12 个作者", cell(page, laksar.DOI, "source"))
        self.assertIn("软件许可未确认", cell(page, laksar.DOI, "source"))
        self.assertIn("65020 区域选择不一致", cell(page, laksar.DOI, "diagnostic"))
        self.assertIn("141108 节点", cell(page, laksar.DOI, "diagnostic"))
        self.assertIn("200ns 是示波器采样非控制周期", cell(page, laksar.DOI, "diagnostic"))
        with tempfile.TemporaryDirectory() as temp:
            for key, mod, k, _ in OPTIONS:
                with self.assertRaises(ValueError):
                    render_catalog(doc, frontier_evidence_index=True,
                                   **{key: (os.environ[k], mod.REVIEWED_RESULT_SHA, Path(temp))})

"""BAM opt-in classification uses only verified retrospective aggregate."""

import copy
import os
import re
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from oeal.paper_experiments import catalog
from tools.workbench import paper_bam_reversal_evidence as bam
from tools.workbench.paper_experiments import render_catalog

UNKNOWN = "本次未加载相应核验凭证"
INDEX = r'<section class="panel" aria-label="前沿按论文核验范围"[^>]*>.*?</section>'


def cell(page, dimension):
    row = re.search(rf'<tr data-frontier-index-doi="{re.escape(bam.DOI)}">(.*?)</tr>', page)
    if row is None:
        raise AssertionError("missing exact BAM frontier row")
    match = re.search(rf'<td data-frontier-dimension="{dimension}">(.*?)</td>', row.group(1))
    if match is None:
        raise AssertionError("missing exact BAM frontier dimension")
    return match.group(1)


class BamReversalIndex(unittest.TestCase):
    def test_no_source_no_upgrade(self):
        with patch.object(bam, "load_bam_reversal_projection", side_effect=AssertionError("no IO")):
            page = render_catalog(catalog(), include_historical=True, frontier_evidence_index=True)
        self.assertEqual(page.count('data-frontier-index-doi="'), 91)
        self.assertEqual(page.count('data-frontier-unknown="1"'), 546)
        self.assertEqual(page.count('data-historical-gate="'), 240)
        self.assertIn(UNKNOWN, cell(page, "source"))
        self.assertIn(UNKNOWN, cell(page, "diagnostic"))

    def test_wrong_route_and_row(self):
        doc = catalog()
        forged = copy.deepcopy(doc)
        next(r for r in forged["entries"] if r["doi"] == bam.DOI)["gates"]["native"] = "pass"
        with self.assertRaisesRegex(ValueError, "differs"):
            render_catalog(forged, frontier_evidence_index=True,
                           bam_reversal_evidence=("a", "b", "c"))
        with self.assertRaises(ValueError):
            render_catalog(doc, frontier_evidence_index=True, bam_reversal_evidence=("a",))
        with self.assertRaisesRegex(ValueError, "reviewed"):
            render_catalog(doc, frontier_evidence_index=True,
                           bam_reversal_evidence=("a", "0" * 64, "c"))
        other = next(r["doi"] for r in doc["entries"] if r["doi"] != bam.DOI)
        with self.assertRaisesRegex(ValueError, "canonical source paper"):
            render_catalog(catalog(doi=other), frontier_evidence_index=True,
                           bam_reversal_evidence=("a", "b", "c"))

    @unittest.skipUnless(
        os.getenv("OEAL_BAM_REVERSAL_RESULT") and os.getenv("OEAL_BAM_REVERSAL_SOURCE"),
        "exact prior BAM aggregate and source required",
    )
    def test_actual_source_retrospective_not_gate(self):
        doc = catalog()
        result = os.environ["OEAL_BAM_REVERSAL_RESULT"]
        source = os.environ["OEAL_BAM_REVERSAL_SOURCE"]
        opts = {"bam_reversal_evidence": (result, bam.RESULT_SHA, source)}
        with (
            patch("benchmarks.frontier_bam_erob.parse_logs",
                  side_effect=AssertionError("decode prohibited")),
            patch("benchmarks.bam_erob_reversal_local.run",
                  side_effect=AssertionError("replay prohibited")),
        ):
            before = render_catalog(doc, include_historical=True, **opts)
            page = render_catalog(
                doc, include_historical=True, frontier_evidence_index=True, **opts
            )
        self.assertEqual(re.sub(INDEX, "", page), before)
        self.assertEqual(page.count('data-frontier-unknown="1"'), 544)
        self.assertEqual(page.count('data-frontier-scoped="1"'), 2)
        self.assertEqual(page.count('data-historical-gate="'), 240)
        self.assertIn("数据独立再分发许可未确认", cell(page, "source"))
        self.assertIn(bam.RESULT_SHA, cell(page, "source"))
        for marker in ("66 次实测换向", "49 个配对对照", "17 个未匹配", "61/65 次",
                       "60 次延时 MAE 15.017→13.800 ms", "错误需求量端口", "0/49", "回顾性输入"):
            self.assertIn(marker, cell(page, "diagnostic"))
        for gate in ("algorithm", "native", "publication", "hardware"):
            self.assertIn(UNKNOWN, cell(page, gate))
        self.assertNotIn(source, page)
        self.assertNotIn(result, page)
        with tempfile.TemporaryDirectory() as temp:
            missing = Path(temp)
            with self.assertRaises(ValueError):
                render_catalog(doc, frontier_evidence_index=True,
                               bam_reversal_evidence=(result, bam.RESULT_SHA, missing))

"""Index of existing verified Hinkkanen archive scopes, not scientific gate promotion."""

import copy
import importlib.util
import json
import os
import re
import unittest
from pathlib import Path
from unittest.mock import patch

from oeal.paper_experiments import catalog
from tools.workbench import paper_hinkkanen_evidence as witness
from tools.workbench.paper_experiments import render_catalog

UNKNOWN = "本次未加载相应核验凭证"
INDEX = r'<section class="panel" aria-label="前沿按论文核验范围"[^>]*>.*?</section>'
D4 = os.environ.get("OEAL_HINKKANEN_PANEL_D4_ROOT")
D2 = os.environ.get("OEAL_HINKKANEN_PANEL_D2_ROOT")
SHA4 = "b65a07cb1a4c2f77790ada16fb476bcb7b3a7ed2fc989274f39b187489ec80f4"
SHA2 = "a0c7f802114dc7a2ccfb85f5a771aaea7217d28b0a5d75edfea40fd53ad85f04"
QUEUE = os.environ.get("OEAL_HINKKANEN_INDEX_QUEUE")
SCIPY = importlib.util.find_spec("scipy")


def cell(page, dimension):
    row = re.search(rf'<tr data-frontier-index-doi="{re.escape(witness.DOI)}">(.*?)</tr>', page)
    if row is None:
        raise AssertionError("missing exact frontier row")
    match = re.search(rf'<td data-frontier-dimension="{dimension}">(.*?)</td>', row.group(1))
    if match is None:
        raise AssertionError("missing exact frontier dimension")
    return match.group(1)


class HinkkanenIndex(unittest.TestCase):
    def test_no_source_no_upgrade(self):
        with patch.object(witness, "load_hinkkanen_projection",
                          side_effect=AssertionError("no IO")):
            doc = catalog()
            page = render_catalog(doc, include_historical=True, frontier_evidence_index=True)
            baseline = render_catalog(doc, include_historical=True)
        self.assertEqual(page.count('data-frontier-index-doi="'), 91)
        self.assertEqual(page.count('data-frontier-unknown="1"'), 546)
        self.assertEqual(page.count('data-historical-gate="'), 240)
        self.assertEqual(re.sub(INDEX, "", page), baseline)

    def test_wrong_identity_and_partial(self):
        doc = catalog()
        forged = copy.deepcopy(doc)
        next(r for r in forged["entries"] if r["doi"] == witness.DOI)["gates"]["native"] = "pass"
        opt = {"frontier_evidence_index": True}
        with self.assertRaisesRegex(ValueError, "differs"):
            render_catalog(forged, hinkkanen_design4_evidence=("a", SHA4), **opt)
        with self.assertRaises(ValueError):
            render_catalog(doc, hinkkanen_design4_evidence=("a",), **opt)
        with self.assertRaisesRegex(ValueError, "trusted lowercase"):
            render_catalog(doc, hinkkanen_design4_evidence=("a", "bad"), **opt)
        other = next(r["doi"] for r in doc["entries"] if r["doi"] != witness.DOI)
        with self.assertRaisesRegex(ValueError, "canonical"):
            render_catalog(catalog(doi=other), hinkkanen_design4_evidence=("a", SHA4), **opt)
        with self.assertRaisesRegex(ValueError, "matching verified archive"):
            render_catalog(doc, hinkkanen_port_case=("design4", "nominal"), **opt)

    @unittest.skipIf(SCIPY, "minimal dependency environment only")
    def test_no_scipy_explicit_failure(self):
        with self.assertRaisesRegex(ValueError, "review dependencies required.*SciPy"):
            render_catalog(catalog(), frontier_evidence_index=True,
                           hinkkanen_design4_evidence=(D4 or "/missing", SHA4))

    @unittest.skipUnless(SCIPY and D4 and D2, "exact two archives and SciPy required")
    def test_actual_archives_distinct_scope(self):
        opts = {"hinkkanen_design4_evidence": (D4, SHA4),
                "hinkkanen_design2_evidence": (D2, SHA2)}
        docs = [catalog()]
        if QUEUE:
            docs.append(json.loads(Path(QUEUE).read_text()))
        with (
            patch("benchmarks.reproduce_hinkkanen.simulate",
                  side_effect=AssertionError("native integration prohibited")),
            patch("benchmarks.reproduce_hinkkanen.run",
                  side_effect=AssertionError("new experiment prohibited")),
        ):
            for doc in docs:
                before = render_catalog(doc, include_historical=True, **opts)
                page = render_catalog(
                    doc, include_historical=True, frontier_evidence_index=True, **opts
                )
                self.assertEqual(re.sub(INDEX, "", page), before)
                self.assertEqual(page.count('data-frontier-index-doi="'), 91)
                self.assertEqual(page.count('data-historical-gate="'), 240)
                self.assertEqual(page.count('data-frontier-unknown="1"'), 542)
                self.assertEqual(page.count('data-frontier-scoped="1"'), 7)
                self.assertEqual(cell(page, "source").count('data-frontier-scoped="1"'), 1)
                self.assertIn("非原始 PDF", cell(page, "source"))
                for gate in ("publication", "hardware"):
                    self.assertIn(UNKNOWN, cell(page, gate))
                native = cell(page, "native")
                for token in (SHA4, SHA2, "1280", "640", "component_checks_passed",
                              "component_checks_failed", "末行无后续区间", "非正式闭环准入"):
                    self.assertIn(token, native)
                diag = cell(page, "diagnostic")
                for token in ("7.569187", "1.693817", "非保护停机", "1.258216987",
                              "appendix_b", "不是额外原生工况"):
                    self.assertIn(token, diag)
                self.assertNotIn(D4, page)
                self.assertNotIn(D2, page)
            doc = docs[0]
            one = render_catalog(doc, frontier_evidence_index=True,
                                 hinkkanen_design2_evidence=(D2, SHA2))
            self.assertEqual(one.count('data-frontier-scoped="1"'), 4)
            self.assertIn("component_checks_failed", cell(one, "native"))
            self.assertNotIn("component_checks_passed", cell(one, "native"))
            with self.assertRaisesRegex(ValueError, "ledger identity"):
                render_catalog(doc, frontier_evidence_index=True,
                               hinkkanen_design4_evidence=(D4, SHA2))
            with self.assertRaises(ValueError):
                render_catalog(doc, frontier_evidence_index=True,
                               hinkkanen_design4_evidence=(D2, SHA4))
            with self.assertRaisesRegex(ValueError, "unreviewed Hinkkanen link case"):
                render_catalog(doc, frontier_evidence_index=True,
                               hinkkanen_design4_evidence=(D4, SHA4),
                               hinkkanen_port_case=("design4", "bogus"))

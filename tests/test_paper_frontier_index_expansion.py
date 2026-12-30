"""Only exact selected source diagnostics enter the opt-in frontier index."""

import copy
import os
import re
import unittest
from unittest.mock import patch

from oeal.paper_experiments import catalog
from tools.workbench import paper_chen_table3_evidence as chen
from tools.workbench import paper_yepes_continuous_evidence as yepes
from tools.workbench import paper_zezula_effective_residual_evidence as zezula
from tools.workbench.paper_experiments import render_catalog

UNKNOWN = "本次未加载相应核验凭证"
INDEX = r'<section class="panel" aria-label="前沿按论文核验范围"[^>]*>.*?</section>'
OPTIONS = (
    ("chen_table3_evidence", chen, "OEAL_INDEX_CHEN_RESULT", "OEAL_INDEX_CHEN_PDF"),
    ("yepes_continuous_evidence", yepes, "OEAL_INDEX_YEPES_RESULT", "OEAL_INDEX_YEPES_SOURCE"),
    ("zezula_effective_residual_evidence", zezula, "OEAL_INDEX_ZEZULA_RESULT",
     "OEAL_INDEX_ZEZULA_SOURCE"),
)


def row(page, doi):
    found = re.search(rf'<tr data-frontier-index-doi="{re.escape(doi)}">(.*?)</tr>', page)
    if found is None:
        raise AssertionError("missing exact frontier row")
    return found.group(1)


def cell(page, doi, dimension):
    found = re.search(rf'<td data-frontier-dimension="{dimension}">(.*?)</td>', row(page, doi))
    if found is None:
        raise AssertionError("missing exact frontier dimension")
    return found.group(1)


class FrontierIndexExpansion(unittest.TestCase):
    def test_no_source_no_upgrade(self):
        doc = catalog()
        with (
            patch.object(chen, "load_chen_table3_projection", side_effect=AssertionError("no IO")),
            patch.object(yepes, "load_yepes_continuous_projection",
                         side_effect=AssertionError("no IO")),
            patch.object(zezula, "load_zezula_effective_residual_projection",
                         side_effect=AssertionError("no IO")),
        ):
            page = render_catalog(doc, include_historical=True, frontier_evidence_index=True)
        self.assertEqual(page.count('data-frontier-index-doi="'), 91)
        self.assertEqual(page.count('data-frontier-unknown="1"'), 546)
        self.assertEqual(page.count('data-historical-gate="'), 240)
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
        "exact existing three sources and reviewed aggregates required",
    )
    def test_actual_source_scopes_not_scientific_gates(self):
        doc = catalog()
        opts = {key: (os.environ[k], mod.RESULT_SHA, os.environ[v]) for key, mod, k, v in OPTIONS}
        before = render_catalog(doc, include_historical=True, **opts)
        page = render_catalog(doc, include_historical=True, frontier_evidence_index=True, **opts)
        self.assertEqual(re.sub(INDEX, "", page), before)
        self.assertEqual(page.count('data-frontier-index-doi="'), 91)
        self.assertEqual(page.count('data-historical-gate="'), 240)
        self.assertEqual(page.count('data-frontier-unknown="1"'), 540)
        self.assertEqual(page.count('data-frontier-scoped="1"'), 6)
        for _, module, k, v in OPTIONS:
            for gate in ("algorithm", "native", "publication", "hardware"):
                self.assertIn(UNKNOWN, cell(page, module.DOI, gate))
            self.assertIn(module.RESULT_SHA, cell(page, module.DOI, "source"))
            self.assertNotIn(os.environ[k], page)
            self.assertNotIn(os.environ[v], page)
        self.assertIn("Table3 数值区间均未重合", cell(page, chen.DOI, "diagnostic"))
        self.assertIn("非同次原始原生轨迹或账本凭证", cell(page, chen.DOI, "diagnostic"))
        self.assertIn("257 个选中节点", cell(page, yepes.DOI, "diagnostic"))
        self.assertIn("两阈值均 0 个未判定", cell(page, yepes.DOI, "diagnostic"))
        self.assertIn("精确阈值等号的合成反例未判定", cell(page, yepes.DOI, "diagnostic"))
        self.assertIn("不是动态六相闭环", cell(page, yepes.DOI, "diagnostic"))
        self.assertIn("288 个编译探针", cell(page, zezula.DOI, "diagnostic"))
        self.assertIn("不辨识真实 Rsc", cell(page, zezula.DOI, "diagnostic"))

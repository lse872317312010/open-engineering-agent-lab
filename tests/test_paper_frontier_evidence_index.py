"""Frontier evidence index uses existing reviewed loaders, not capability guesses."""

import copy
import json
import os
import re
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from oeal.paper_experiments import catalog
from tools.workbench import paper_confirmation_evidence as confirmation
from tools.workbench import paper_lc_evidence as lc
from tools.workbench import paper_mai_mixed_holonomy_evidence as mai
from tools.workbench.paper_experiments import main, render_catalog

UNKNOWN = "本次未加载相应核验凭证"
INDEX = r'<section class="panel" aria-label="前沿按论文核验范围"[^>]*>.*?</section>'
LC_LEDGER = "df7a94896e1a080919da930b250a79a140ec9280edc25d7222d4684869a816f8"


def row(page, doi):
    match = re.search(rf'<tr data-frontier-index-doi="{re.escape(doi)}">(.*?)</tr>', page)
    if match is None:
        raise AssertionError("missing exact frontier row")
    return match.group(1)


def cell(page, doi, dimension):
    match = re.search(rf'<td data-frontier-dimension="{dimension}">(.*?)</td>', row(page, doi))
    if match is None:
        raise AssertionError("missing exact frontier dimension")
    return match.group(1)


class FrontierEvidenceIndex(unittest.TestCase):
    def test_empty_is_unknown_not_capability(self):
        doc = catalog()
        before = render_catalog(doc, include_historical=True)
        with (
            patch.object(lc, "load_lc_projection", side_effect=AssertionError("no local IO")),
            patch.object(confirmation, "load_confirmation_projection",
                         side_effect=AssertionError("no local IO")),
            patch.object(mai, "load_mai_mixed_holonomy_projection",
                         side_effect=AssertionError("no local IO")),
        ):
            after = render_catalog(doc, include_historical=True, frontier_evidence_index=True)
        self.assertEqual(after.count('data-frontier-index-doi="'), 91)
        self.assertEqual(after.count('data-frontier-unknown="1"'), 91 * 6)
        self.assertNotIn('data-frontier-scoped="1"', after)
        self.assertEqual(re.sub(INDEX, "", after), before)
        self.assertEqual(after.count('data-historical-gate="'), 240)
        self.assertEqual(render_catalog(doc, include_historical=True), before)
        self.assertIn("documented_checkout_entrypoint", row(after, lc.DOI))
        self.assertIn(UNKNOWN, cell(after, lc.DOI, "native"))

    def test_invalid_catalog_or_receipt_never_upgrades(self):
        doc = catalog()
        forged = copy.deepcopy(doc)
        next(r for r in forged["entries"] if r["doi"] == lc.DOI)["gates"]["native"] = "pass"
        with self.assertRaisesRegex(ValueError, "differs"):
            render_catalog(forged, frontier_evidence_index=True)
        with self.assertRaisesRegex(ValueError, "ledger"):
            render_catalog(doc, frontier_evidence_index=True,
                           lc_confirmation=("missing", "0" * 64))
        with self.assertRaisesRegex(ValueError, "unknown LC case"):
            render_catalog(doc, frontier_evidence_index=True,
                           lc_evidence=("missing", "0" * 64, "bad-case"))
        with self.assertRaisesRegex(ValueError, "requires result"):
            render_catalog(doc, frontier_evidence_index=True, mai_mixed_holonomy_evidence=("a",))
        with self.assertRaisesRegex(ValueError, "canonical paper"):
            render_catalog(catalog(doi=lc.DOI), frontier_evidence_index=True,
                           mai_mixed_holonomy_evidence=("a", "b", "c"))

    def test_bad_cli_no_output(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            doc = root / "catalog.json"
            doc.write_text(json.dumps(catalog()), encoding="utf-8")
            out = root / "page.html"
            args = ["--catalog", str(doc), "--output", str(out), "--frontier-evidence-index"]
            with self.assertRaisesRegex(ValueError, "ledger"):
                main([*args, "--local-lc-confirmation", "missing", "0" * 64])
            self.assertFalse(out.exists())
            with self.assertRaises(SystemExit):
                main([*args, "--local-mai-mixed-holonomy", "partial"])
            self.assertFalse(out.exists())

    @unittest.skipUnless(
        all(os.getenv("OEAL_INDEX_" + k.upper() + "_CONFIRM") for k in confirmation.PROFILES),
        "exact prior confirmation archives required",
    )
    def test_math_only_remains_native_unknown(self):
        doc = catalog()
        options = {
            k + "_confirmation": (Path(os.environ["OEAL_INDEX_" + k.upper() + "_CONFIRM"]),
                                  pin["ledger"])
            for k, pin in confirmation.PROFILES.items()
        }
        result = render_catalog(doc, frontier_evidence_index=True, **options)
        for pin in confirmation.PROFILES.values():
            doi = pin["doi"]
            self.assertIn("未重新读取 PDF", cell(result, doi, "source"))
            self.assertIn("限定递推确认", cell(result, doi, "algorithm"))
            self.assertIn(pin["ledger"], cell(result, doi, "algorithm"))
            for gate in ("native", "publication", "hardware"):
                self.assertIn(UNKNOWN, cell(result, doi, gate))

    @unittest.skipUnless(os.getenv("OEAL_INDEX_LC_ROOT"), "exact prior LC ledger required")
    def test_native_stop_and_math_independence(self):
        doc = catalog()
        root = Path(os.environ["OEAL_INDEX_LC_ROOT"])
        result = render_catalog(doc, frontier_evidence_index=True,
                                lc_evidence=(root, LC_LEDGER, "wide_zc"))
        self.assertIn("stop_command", cell(result, lc.DOI, "native"))
        self.assertIn("保护停止不算完成", cell(result, lc.DOI, "native"))
        self.assertIn(LC_LEDGER, cell(result, lc.DOI, "native"))
        for gate in ("algorithm", "publication", "hardware"):
            self.assertIn(UNKNOWN, cell(result, lc.DOI, gate))
        self.assertNotIn(str(root), result)
        with self.assertRaisesRegex(ValueError, "ledger identity"):
            render_catalog(doc, frontier_evidence_index=True,
                           lc_evidence=(root, "0" * 64, "table_zp"))

    @unittest.skipUnless(
        os.getenv("OEAL_INDEX_MAI_RESULT") and os.getenv("OEAL_INDEX_MAI_SOURCE"),
        "exact prior Mai result/source required",
    )
    def test_source_diagnostic_only(self):
        doc = catalog()
        args = (os.environ["OEAL_INDEX_MAI_RESULT"], mai.RESULT_SHA,
                os.environ["OEAL_INDEX_MAI_SOURCE"])
        result = render_catalog(doc, frontier_evidence_index=True, mai_mixed_holonomy_evidence=args)
        self.assertIn("四份原始 FEM 数据身份", cell(result, mai.DOI, "source"))
        self.assertIn("540 个", cell(result, mai.DOI, "diagnostic"))
        for gate in ("algorithm", "native", "publication", "hardware"):
            self.assertIn(UNKNOWN, cell(result, mai.DOI, gate))

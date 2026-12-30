"""Exact source, archived input and digital-only Zwerger opt-in navigation."""

import copy
import os
import re
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from benchmarks import confirm_zwerger_body
from oeal.paper_experiments import catalog
from tools.workbench.paper_experiments import _portfolio_data, render_catalog
from tools.workbench.paper_zwerger_confirmation_evidence import DOI, LEDGER
from tools.workbench.paper_zwerger_port_links import (
    CASE,
    load_zwerger_port_links,
    render_zwerger_port_links,
)


def historical():
    doc = catalog()
    return next(r for r in _portfolio_data(doc, doc["entries"])[0] if r["doi"] == DOI)


class Guards(unittest.TestCase):
    def test_missing_archive_and_bad_option(self):
        for option in ((), ("pdf",), ("pdf", ""), True):
            with self.assertRaisesRegex(ValueError, "PDF and case"):
                render_catalog(catalog(), zwerger_port_links=option)
        with self.assertRaisesRegex(ValueError, "confirmation archive"):
            render_catalog(catalog(), zwerger_port_links=("missing", CASE))

    def test_wrong_case_and_ledger_before_io(self):
        row = historical()
        for case, ledger in (("untuned-stop", LEDGER), (CASE, "0" * 64)):
            with self.assertRaisesRegex(ValueError, "case and ledger"):
                load_zwerger_port_links("missing", ledger, "missing", case, row)


@unittest.skipUnless(
    os.getenv("OEAL_ZWERGER_LINK_ROOT") and os.getenv("OEAL_ZWERGER_LINK_PDF"),
    "exact private source and prior confirmation archive required",
)
class Actual(unittest.TestCase):
    def setUp(self):
        self.archive = Path(os.environ["OEAL_ZWERGER_LINK_ROOT"])
        self.pdf = Path(os.environ["OEAL_ZWERGER_LINK_PDF"])
        self.row = historical()

    def test_exact_archived_ports_and_additive_render(self):
        with patch.object(
            confirm_zwerger_body,
            "verify_native_regression",
            side_effect=AssertionError("no native run"),
        ):
            p = load_zwerger_port_links(self.archive, LEDGER, self.pdf, CASE, self.row)
            h = render_zwerger_port_links(p)
            doc = catalog()
            kw = dict(include_historical=True, zwerger_confirmation=(self.archive, LEDGER))
            old = render_catalog(doc, **kw)
            full = render_catalog(doc, **kw, zwerger_port_links=(self.pdf, CASE))
        self.assertEqual(len(p["ref"].ports), 28)
        self.assertEqual(len(p["ref"].streams), 2)
        self.assertEqual(len(p["archived_input"]), len(p["digital"]))
        self.assertEqual(len(p["digital"]), 200)
        self.assertEqual(p["digital"][-1]["time_s"], 0.0199)
        self.assertEqual(full.count(h), 1)
        self.assertEqual(full.replace(h, "", 1), old)
        self.assertEqual(render_catalog(doc, **kw), old)
        for marker in ("19.9ms", "不是实际 ADC", "末记录无已存档物理区间终点", "18步保护停止"):
            self.assertIn(marker, h)
        ids = re.findall(r'\bid="([^"]+)"', h)
        self.assertEqual(len(ids), len(set(ids)))
        self.assertTrue(set(re.findall(r'\bhref="#([^"]+)"', h)) <= set(ids))
        for bad in (str(self.archive), str(self.pdf), "data:text/csv", "file:", "<img", "<script"):
            self.assertNotIn(bad, h)

    def test_tampered_identity(self):
        for row in (dict(self.row, remaining_gate="fake"), dict(self.row, source_url="fake")):
            with self.assertRaisesRegex(ValueError, "canonical historical"):
                load_zwerger_port_links(self.archive, LEDGER, self.pdf, CASE, row)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            linked = root / "link.pdf"
            linked.symlink_to(self.pdf)
            with self.assertRaisesRegex(ValueError, "unlinked Zwerger PDF"):
                load_zwerger_port_links(self.archive, LEDGER, linked, CASE, self.row)
            linked.unlink()
            wrong = root / "wrong.pdf"
            with wrong.open("xb") as fp:
                fp.write(b"%PDF-")
            with self.assertRaisesRegex(ValueError, "unlinked Zwerger PDF"):
                load_zwerger_port_links(self.archive, LEDGER, wrong, CASE, self.row)
            changed = root / "archive"
            shutil.copytree(self.archive, changed)
            p = changed / "trace.csv"
            self.assertFalse(p.is_symlink())
            p.write_bytes(p.read_bytes() + b"\n")
            with self.assertRaisesRegex(ValueError, "CSV identity"):
                load_zwerger_port_links(changed, LEDGER, self.pdf, CASE, copy.deepcopy(self.row))

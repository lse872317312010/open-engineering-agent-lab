"""Opt-in source identity and coexistence checks; no native replay."""

import copy
import os
import tempfile
import unittest
from pathlib import Path

from oeal.paper_experiments import catalog, load_manifest
from tools.workbench import paper_zhou_czd_fig17_evidence as panel
from tools.workbench.paper_experiments import render_catalog
from tools.workbench.paper_zhou_dp_czd_evidence import RESULT_SHA as OLD_SHA


class TestZhouCzdFig17Panel(unittest.TestCase):
    def setUp(self):
        self.doc = catalog()
        self.row = next(r for r in self.doc["entries"] if r["doi"] == panel.DOI)
        self.manifest = next(r for r in load_manifest()["entries"] if r["doi"] == panel.DOI)

    def test_forgeries_and_default(self):
        row = copy.deepcopy(self.row)
        row["remaining_gate"] = "forged"
        with self.assertRaises(ValueError):
            panel.load_zhou_czd_fig17_projection(
                "missing", panel.RESULT_SHA, "missing", row, self.manifest
            )
        wrong = copy.deepcopy(self.manifest)
        wrong["entrypoint"]["sha256"] = "0" * 64
        with self.assertRaises(ValueError):
            panel.load_zhou_czd_fig17_projection(
                "missing", panel.RESULT_SHA, "missing", self.row, wrong
            )
        with self.assertRaises(ValueError):
            panel.load_zhou_czd_fig17_projection(
                "missing", "0" * 64, "missing", self.row, self.manifest
            )
        default = render_catalog(self.doc)
        self.assertNotIn('data-local-evidence="zhou-czd-fig17"', default)
        with self.assertRaises(ValueError):
            render_catalog(self.doc, zhou_czd_fig17_evidence=("missing",))
        with self.assertRaises(ValueError):
            render_catalog(self.doc, zhou_czd_fig17_evidence=("missing", "0" * 64, "missing"))
        forged = copy.deepcopy(self.doc)
        next(r for r in forged["entries"] if r["doi"] == panel.DOI)["remaining_gate"] = "bad"
        with self.assertRaises(ValueError):
            render_catalog(forged, zhou_czd_fig17_evidence=("missing", panel.RESULT_SHA, "missing"))
        other = catalog(doi="10.3390/act15030134")
        with self.assertRaises(ValueError):
            render_catalog(other, zhou_czd_fig17_evidence=("missing", panel.RESULT_SHA, "missing"))

    def fixture(self):
        source = os.environ.get("OEAL_ZHOU_FIG17_PDF")
        result = os.environ.get("OEAL_ZHOU_FIG17_RESULT")
        if not source or not result:
            self.skipTest("exact operator-local source/result not supplied")
        return result, panel.RESULT_SHA, source

    def test_exact_and_source_guard(self):
        option = self.fixture()
        r = panel.load_zhou_czd_fig17_projection(*option, self.row, self.manifest)
        html = panel.render_local_zhou_czd_fig17(r)
        self.assertIn("0.30 降到 0.95 A", html)
        self.assertIn("THD₂:₂₀", html)
        self.assertNotIn(option[0], html)
        self.assertNotIn(option[2], html)
        self.assertNotIn("<script", html)
        self.assertNotIn("<img", html)
        with tempfile.TemporaryDirectory() as t:
            p = Path(t).resolve() / "fake.pdf"
            with p.open("wb") as f:
                f.write(b"%PDF-")
                f.truncate(7566034)
            with self.assertRaises(ValueError):
                panel.load_zhou_czd_fig17_projection(
                    option[0], option[1], p, self.row, self.manifest
                )
            p.unlink()
            p.symlink_to(Path(option[2]).resolve())
            with self.assertRaises(ValueError):
                panel.load_zhou_czd_fig17_projection(
                    option[0], option[1], p, self.row, self.manifest
                )

    def test_index_scope(self):
        opt = self.fixture()
        html = render_catalog(self.doc, zhou_czd_fig17_evidence=opt, frontier_evidence_index=True)
        self.assertEqual(html.count('data-frontier-scoped="1"'), 4)
        self.assertEqual(html.count('data-frontier-unknown="1"'), 542)
        self.assertEqual(html.count('data-local-evidence="zhou-czd-fig17"'), 1)
        self.assertIn("未重跑或直接验逐拍账本", html)

    def test_old_pane_coexists(self):
        opt = self.fixture()
        old = os.environ.get("OEAL_ZHOU_CZD_OLD_RESULT")
        if not old:
            self.skipTest("exact operator-local old result not supplied")
        oldhtml = render_catalog(self.doc, zhou_czd_evidence=(old, OLD_SHA, opt[2]))
        both = render_catalog(
            self.doc, zhou_czd_evidence=(old, OLD_SHA, opt[2]), zhou_czd_fig17_evidence=opt
        )
        r = panel.load_zhou_czd_fig17_projection(*opt, self.row, self.manifest)
        pane = panel.render_local_zhou_czd_fig17(r)
        self.assertIn(pane, both)
        self.assertEqual(both.replace(pane, "", 1), oldhtml)
        # New pane is appended, not inserted into the old numeric evidence itself.
        self.assertIn("Zhou/Kan Liu DP-CZD", both)
        self.assertIn("Zhou/Kan Liu DP-CZD", oldhtml)


if __name__ == "__main__":
    unittest.main()

"""Exact private Laksar holdout pane, old-pane and index guards."""

import copy
import os
import tempfile
import unittest
from pathlib import Path

from oeal.paper_experiments import catalog, load_manifest
from tools.workbench import paper_laksar_holdout_evidence as panel
from tools.workbench.paper_experiments import render_catalog
from tools.workbench.paper_laksar_fivephase_evidence import REVIEWED_RESULT_SHA as OLD_SHA


class TestLaksarHoldoutPanel(unittest.TestCase):
    def setUp(self):
        self.doc = catalog()
        self.row = next(r for r in self.doc["entries"] if r["doi"] == panel.DOI)
        self.manifest = next(r for r in load_manifest()["entries"] if r["doi"] == panel.DOI)

    def fixture(self):
        src = os.environ.get("OEAL_LAKSAR_HOLDOUT_SOURCE")
        result = os.environ.get("OEAL_LAKSAR_HOLDOUT_RESULT")
        if not src or not result:
            self.skipTest("exact operator-local source/result absent")
        return result, panel.RESULT_SHA, src

    def test_guards(self):
        wrong = copy.deepcopy(self.row)
        wrong["remaining_gate"] = "bad"
        with self.assertRaises(ValueError):
            panel.load_laksar_holdout_projection(
                "bad", panel.RESULT_SHA, "bad", wrong, self.manifest
            )
        wrong = copy.deepcopy(self.manifest)
        wrong["entrypoint"]["sha256"] = "0" * 64
        with self.assertRaises(ValueError):
            panel.load_laksar_holdout_projection("bad", panel.RESULT_SHA, "bad", self.row, wrong)
        with self.assertRaises(ValueError):
            panel.load_laksar_holdout_projection("bad", "0" * 64, "bad", self.row, self.manifest)
        default = render_catalog(self.doc)
        self.assertNotIn('data-local-evidence="laksar-holdout"', default)
        with self.assertRaises(ValueError):
            render_catalog(self.doc, laksar_holdout_evidence=("bad",))
        with self.assertRaises(ValueError):
            render_catalog(self.doc, laksar_holdout_evidence=("bad", "0" * 64, "bad"))
        forged = copy.deepcopy(self.doc)
        next(r for r in forged["entries"] if r["doi"] == panel.DOI)["remaining_gate"] = "bad"
        with self.assertRaises(ValueError):
            render_catalog(forged, laksar_holdout_evidence=("bad", panel.RESULT_SHA, "bad"))
        with self.assertRaises(ValueError):
            render_catalog(
                catalog(doi="10.3390/act15030134"),
                laksar_holdout_evidence=("bad", panel.RESULT_SHA, "bad"),
            )

    def test_actual_loader_and_privacy(self):
        opt = self.fixture()
        r = panel.load_laksar_holdout_projection(*opt, self.row, self.manifest)
        h = panel.render_local_laksar_holdout(r)
        self.assertIn("时间分离，不是独立实验", h)
        self.assertIn("源域外拒绝", h)
        self.assertIn("第三谐波差", h)
        self.assertNotIn("<script", h)
        self.assertNotIn("<img", h)
        self.assertNotIn(opt[0], h)
        self.assertNotIn(opt[2], h)
        with tempfile.TemporaryDirectory() as t:
            p = Path(t).resolve() / "linked"
            p.symlink_to(Path(opt[2]).resolve(), target_is_directory=True)
            with self.assertRaises(ValueError):
                panel.load_laksar_holdout_projection(opt[0], opt[1], p, self.row, self.manifest)
            p.unlink()
            p.mkdir()
            with self.assertRaises(ValueError):
                panel.load_laksar_holdout_projection(opt[0], opt[1], p, self.row, self.manifest)

    def test_index_scope(self):
        opt = self.fixture()
        h = render_catalog(self.doc, laksar_holdout_evidence=opt, frontier_evidence_index=True)
        self.assertEqual(h.count('data-frontier-scoped="1"'), 2)
        self.assertEqual(h.count('data-frontier-unknown="1"'), 544)
        self.assertEqual(h.count('data-local-evidence="laksar-holdout"'), 1)

    def test_prior_pane_byte_identical(self):
        opt = self.fixture()
        old = os.environ.get("OEAL_LAKSAR_OLD_RESULT")
        if not old:
            self.skipTest("exact prior result missing")
        prev = (old, OLD_SHA, opt[2])
        a = render_catalog(self.doc, laksar_evidence=prev)
        c = render_catalog(self.doc, laksar_evidence=prev, laksar_holdout_evidence=opt)
        h = panel.render_local_laksar_holdout(
            panel.load_laksar_holdout_projection(*opt, self.row, self.manifest)
        )
        self.assertEqual(c.replace(h, "", 1), a)
        both = render_catalog(
            self.doc,
            laksar_evidence=prev,
            laksar_holdout_evidence=opt,
            frontier_evidence_index=True,
        )
        self.assertEqual(both.count('data-frontier-scoped="1"'), 4)
        self.assertEqual(both.count('data-frontier-unknown="1"'), 544)


if __name__ == "__main__":
    unittest.main()

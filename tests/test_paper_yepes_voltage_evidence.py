"""Exact local source/panel identity and optional scope tests."""

import copy
import os
import tempfile
import unittest
from pathlib import Path

from oeal.paper_experiments import catalog, load_manifest
from tools.workbench import paper_yepes_voltage_evidence as panel
from tools.workbench.paper_experiments import render_catalog
from tools.workbench.paper_yepes_continuous_evidence import RESULT_SHA as CURRENT_SHA


class TestYepesVoltagePanel(unittest.TestCase):
    def setUp(self):
        self.doc = catalog()
        self.row = next(r for r in self.doc["entries"] if r["doi"] == panel.DOI)
        self.manifest = next(r for r in load_manifest()["entries"] if r["doi"] == panel.DOI)

    def fixture(self):
        s = os.environ.get("OEAL_YEPES_VOLTAGE_SOURCE")
        p = os.environ.get("OEAL_YEPES_VOLTAGE_PRIOR")
        r = os.environ.get("OEAL_YEPES_VOLTAGE_RESULT")
        if not s or not p or not r:
            self.skipTest("exact operator-local source fixture missing")
        return r, panel.RESULT_SHA, s, p

    def test_guards(self):
        wrong = copy.deepcopy(self.row)
        wrong["remaining_gate"] = "bad"
        with self.assertRaises(ValueError):
            panel.load_yepes_voltage_projection(
                "bad", panel.RESULT_SHA, "bad", "bad", wrong, self.manifest
            )
        wrong = copy.deepcopy(self.manifest)
        wrong["entrypoint"]["sha256"] = "0" * 64
        with self.assertRaises(ValueError):
            panel.load_yepes_voltage_projection(
                "bad", panel.RESULT_SHA, "bad", "bad", self.row, wrong
            )
        with self.assertRaises(ValueError):
            panel.load_yepes_voltage_projection(
                "bad", "0" * 64, "bad", "bad", self.row, self.manifest
            )
        d = render_catalog(self.doc)
        self.assertNotIn('data-local-evidence="yepes-voltage"', d)
        with self.assertRaises(ValueError):
            render_catalog(self.doc, yepes_voltage_evidence=("bad",))
        with self.assertRaises(ValueError):
            render_catalog(self.doc, yepes_voltage_evidence=("bad", "0" * 64, "bad", "bad"))
        forged = copy.deepcopy(self.doc)
        next(r for r in forged["entries"] if r["doi"] == panel.DOI)["remaining_gate"] = "bad"
        with self.assertRaises(ValueError):
            render_catalog(forged, yepes_voltage_evidence=("bad", panel.RESULT_SHA, "bad", "bad"))
        with self.assertRaises(ValueError):
            render_catalog(
                catalog(doi="10.3390/act15030134"),
                yepes_voltage_evidence=("bad", panel.RESULT_SHA, "bad", "bad"),
            )

    def test_exact_loader_and_privacy(self):
        opt = self.fixture()
        r = panel.load_yepes_voltage_projection(*opt, self.row, self.manifest)
        h = panel.render_local_yepes_voltage(r)
        self.assertIn("94/89/0", h)
        self.assertIn("非定向舍入", h)
        self.assertNotIn("<script", h)
        self.assertNotIn("<img", h)
        for p in (opt[0], opt[2], opt[3]):
            self.assertNotIn(p, h)
        with tempfile.TemporaryDirectory() as d:
            root = Path(d).resolve()
            f = root / "wrong.json"
            f.write_bytes(b"wrong")
            with self.assertRaises(ValueError):
                panel.load_yepes_voltage_projection(
                    opt[0], opt[1], opt[2], f, self.row, self.manifest
                )
            source = root / "linked"
            source.symlink_to(Path(opt[2]).resolve(), target_is_directory=True)
            with self.assertRaises(ValueError):
                panel.load_yepes_voltage_projection(
                    opt[0], opt[1], source, opt[3], self.row, self.manifest
                )

    def test_index_scope(self):
        opt = self.fixture()
        h = render_catalog(self.doc, yepes_voltage_evidence=opt, frontier_evidence_index=True)
        self.assertEqual(h.count('data-frontier-scoped="1"'), 3)
        self.assertEqual(h.count('data-frontier-unknown="1"'), 543)
        self.assertEqual(h.count('data-local-evidence="yepes-voltage"'), 1)

    def test_both_prior_panes_byte_identical(self):
        opt = self.fixture()
        cur = os.environ.get("OEAL_YEPES_CONTINUOUS_RESULT")
        if not cur:
            self.skipTest("exact earlier current-only aggregate missing")
        old = (opt[3], panel.PRIOR_SHA, opt[2])
        previous = (cur, CURRENT_SHA, opt[2])
        a = render_catalog(self.doc, yepes_evidence=old, yepes_continuous_evidence=previous)
        b = render_catalog(
            self.doc,
            yepes_evidence=old,
            yepes_continuous_evidence=previous,
            yepes_voltage_evidence=opt,
        )
        r = panel.load_yepes_voltage_projection(*opt, self.row, self.manifest)
        h = panel.render_local_yepes_voltage(r)
        self.assertEqual(b.replace(h, "", 1), a)
        both = render_catalog(
            self.doc,
            yepes_evidence=old,
            yepes_continuous_evidence=previous,
            yepes_voltage_evidence=opt,
            frontier_evidence_index=True,
        )
        self.assertEqual(both.count('data-frontier-scoped="1"'), 5)
        self.assertEqual(both.count('data-frontier-unknown="1"'), 543)


if __name__ == "__main__":
    unittest.main()

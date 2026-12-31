"""Exact Fig4 private route, canonical provenance and old pane coexistence."""

import copy
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from oeal.paper_experiments import catalog
from tools.workbench import paper_wang_ssfm_current_evidence as panel
from tools.workbench.paper_experiments import render_catalog


class TestWangFig4Panel(unittest.TestCase):
    def test_default_row_and_manifest_guards(self):
        doc = catalog(doi=panel.DOI)
        row = doc["entries"][0]
        self.assertNotIn("wang-ssfm-current-derived", render_catalog(doc))
        for bad in (
            dict(row, label="forged"),
            dict(row, scope="forged"),
            dict(row, source_url="https://example.org"),
            dict(row, queue_match="not_in_queue"),
        ):
            with self.assertRaisesRegex(ValueError, "canonical Wang Fig4 catalog row differs"):
                panel.load_wang_ssfm_current_projection(
                    "missing", panel.RESULT_SHA, "missing", "missing", bad
                )
        with self.assertRaisesRegex(ValueError, "result digest required"):
            panel.load_wang_ssfm_current_projection("missing", "0" * 64, "missing", "missing", row)
        with (
            patch.object(panel, "MANIFEST_SHA", "0" * 64),
            self.assertRaisesRegex(ValueError, "manifest differs"),
        ):
            panel.load_wang_ssfm_current_projection(
                "missing", panel.RESULT_SHA, "missing", "missing", row
            )
        with self.assertRaises(ValueError):
            render_catalog(doc, wang_ssfm_current_evidence=("missing", "missing"))

    @unittest.skipUnless(
        all(
            os.getenv(k)
            for k in ("OEAL_WANG_FIG4_PDF", "OEAL_WANG_FIG4_RESULT", "OEAL_WANG_FIG5_RESULT")
        ),
        "exact reviewed local source/result absent",
    )
    def test_actual_and_old_panel(self):
        result = Path(os.environ["OEAL_WANG_FIG4_RESULT"]).absolute()
        pdf = Path(os.environ["OEAL_WANG_FIG4_PDF"]).absolute()
        prior = Path(os.environ["OEAL_WANG_FIG5_RESULT"]).absolute()
        doc = catalog(doi=panel.DOI)
        row = doc["entries"][0]
        newopt = (result, panel.RESULT_SHA, pdf, prior)
        oldopt = (prior, panel.OLD_SHA, pdf)
        r = panel.load_wang_ssfm_current_projection(*newopt, row)
        fragment = panel.render_local_wang_ssfm_current(r)
        for term in (
            "1.4391015",
            "1.00728,1.29145",
            "152次",
            "无积分步",
            "0.3未知",
            "不是独立实验",
            "不判定作者错误",
            panel.RESULT_SHA,
        ):
            self.assertIn(term, fragment)
        for term in (
            str(result),
            str(pdf),
            str(prior),
            "<script",
            "<iframe",
            "file://",
            "data:image",
        ):
            self.assertNotIn(term, fragment)
        with patch(
            "benchmarks.wang_ssfm_current_consistency.run", side_effect=AssertionError("replay")
        ):
            old = render_catalog(doc, wang_ssfm_evidence=oldopt)
            both = render_catalog(doc, wang_ssfm_evidence=oldopt, wang_ssfm_current_evidence=newopt)
        self.assertEqual(both.count(fragment), 1)
        self.assertEqual(both.replace(fragment, ""), old)
        joined = copy.deepcopy(doc)
        joined["queue_sha256"] = "a" * 64
        joined["entries"][0].update(
            queue_match="matched",
            queue_metadata=dict(
                doi=panel.DOI, title="Metadata only", year=2026, evidence_level="metadata_only"
            ),
        )
        with self.assertRaises(ValueError):
            panel.load_wang_ssfm_current_projection(*newopt, joined["entries"][0])
        self.assertIn(fragment, render_catalog(joined, wang_ssfm_current_evidence=newopt))
        self.assertEqual(joined["entries"][0]["queue_match"], "matched")
        forged = copy.deepcopy(joined)
        forged["entries"][0]["remaining_gate"] = "forged"
        with self.assertRaises(ValueError):
            render_catalog(forged, wang_ssfm_current_evidence=newopt)
        with tempfile.TemporaryDirectory() as d:
            root = Path(d).resolve()
            bad = root / "bad.json"
            bad.write_bytes(result.read_bytes() + b" ")
            with self.assertRaisesRegex(ValueError, "aggregate bytes differ"):
                panel.load_wang_ssfm_current_projection(bad, panel.RESULT_SHA, pdf, prior, row)
            wrong = root / "wrong.pdf"
            wrong.write_bytes(b"not source")
            with self.assertRaises(ValueError):
                panel.load_wang_ssfm_current_projection(result, panel.RESULT_SHA, wrong, prior, row)
            wrongold = root / "old.json"
            wrongold.write_bytes(prior.read_bytes() + b" ")
            with self.assertRaises(ValueError):
                panel.load_wang_ssfm_current_projection(
                    result, panel.RESULT_SHA, pdf, wrongold, row
                )
            link = root / "linked.pdf"
            link.symlink_to(pdf)
            with self.assertRaises(ValueError):
                panel.load_wang_ssfm_current_projection(result, panel.RESULT_SHA, link, prior, row)
            link.unlink()
        with patch.object(panel, "PINS", dict(panel.PINS, **{panel.ENTRY: "0" * 64})):
            with self.assertRaisesRegex(ValueError, "runtime code differs"):
                panel.load_wang_ssfm_current_projection(*newopt, row)
        changed = copy.deepcopy(r)
        changed["independent_hardware_acceptance"] = True
        with self.assertRaises(ValueError):
            panel._validate(changed)


if __name__ == "__main__":
    unittest.main()

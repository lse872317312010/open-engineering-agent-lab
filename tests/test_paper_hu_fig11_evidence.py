"""Exact Hu Fig.11 private aggregate tests, no solver or source graphics."""

import copy
import os
import tempfile
import unittest
from pathlib import Path

from oeal.paper_experiments import catalog, load_manifest
from tools.workbench import paper_hu_fig11_evidence as panel
from tools.workbench.paper_experiments import render_catalog


def rows():
    return (
        catalog(doi=panel.DOI)["entries"][0],
        next(r for r in load_manifest()["entries"] if r["doi"] == panel.DOI),
    )


class HuFig11PanelTests(unittest.TestCase):
    def test_direct_row_identity_and_default(self):
        c, m = rows()
        self.assertNotIn("hu-fig11-pattern-peaks", render_catalog(catalog(doi=panel.DOI)))
        for a, b in (
            (dict(c, remaining_gate="fabricated"), m),
            (dict(c, queue_match="not_in_queue"), m),
            (c, dict(m, remaining_gate="fabricated")),
            (dict(c, extra="fake"), m),
        ):
            with self.assertRaisesRegex(ValueError, "canonical Hu Fig11"):
                panel.load_hu_fig11_projection("missing", panel.RESULT_SHA, "missing", a, b)
        with self.assertRaisesRegex(ValueError, "reviewed"):
            panel.load_hu_fig11_projection("missing", "0" * 64, "missing", c, m)

    @unittest.skipUnless(
        os.getenv("OEAL_HU_FIG11_RESULT") and os.getenv("OEAL_HU_FIG11_PDF"),
        "reviewed local inputs absent",
    )
    def test_actual_scope_and_join(self):
        result = Path(os.environ["OEAL_HU_FIG11_RESULT"]).absolute()
        pdf = Path(os.environ["OEAL_HU_FIG11_PDF"]).absolute()
        r = panel.load_hu_fig11_projection(result, panel.RESULT_SHA, pdf, *rows())
        s = panel.render_local_hu_fig11(r)
        for phrase in (
            "14/20",
            "20/20",
            "0.257620",
            "6.598309",
            "6.619996",
            "无量纲",
            "α_A/Ts",
            "ωe·Th",
            "K=0.2、0.3",
            "K=0.4",
            "不是统计置信区间",
            "β=|p+q|²",
            "RA/L",
            "实际",
            panel.RESULT_SHA,
        ):
            self.assertIn(phrase, s)
        for phrase in (str(result), str(pdf), "<img", "<svg", "<script", "file://", "data:image"):
            self.assertNotIn(phrase, s)
        doc = catalog(doi=panel.DOI)
        opts = {"hu_fig11_evidence": (result, panel.RESULT_SHA, pdf)}
        unjoined = render_catalog(doc, **opts)
        self.assertEqual(unjoined.count('data-local-evidence="hu-fig11-pattern-peaks"'), 1)
        joined = copy.deepcopy(doc)
        joined["queue_sha256"] = "a" * 64
        joined["entries"][0].update(
            queue_match="matched",
            queue_metadata=dict(
                doi=panel.DOI, title="Metadata only", year=2025, evidence_level="metadata_only"
            ),
        )
        page = render_catalog(joined, **opts)
        self.assertIn(s, page)
        self.assertIn("Metadata only", page)
        self.assertEqual(joined["entries"][0]["queue_match"], "matched")
        joined["entries"][0]["remaining_gate"] = "fabricated"
        with self.assertRaisesRegex(ValueError, "differs"):
            render_catalog(joined, **opts)
        for key in ("scientific_acceptance", "hardware_acceptance"):
            changed = copy.deepcopy(r)
            changed[key] = True
            with self.assertRaises(ValueError):
                panel._validate(changed)
        changed = copy.deepcopy(r)
        changed["paired_peak_comparisons"]["0.3"]["ab"]["source_2pt_order"] = "constant_higher"
        with self.assertRaisesRegex(ValueError, "ranking"):
            panel._validate(changed)

    @unittest.skipUnless(
        os.getenv("OEAL_HU_FIG11_RESULT") and os.getenv("OEAL_HU_FIG11_PDF"),
        "reviewed local inputs absent",
    )
    def test_actual_tamper_and_symlink(self):
        result = Path(os.environ["OEAL_HU_FIG11_RESULT"]).absolute()
        pdf = Path(os.environ["OEAL_HU_FIG11_PDF"]).absolute()
        with tempfile.TemporaryDirectory() as d:
            root = Path(d).resolve()
            changed = root / "result.json"
            changed.write_bytes(result.read_bytes() + b" ")
            with self.assertRaises(ValueError):
                panel.load_hu_fig11_projection(changed, panel.RESULT_SHA, pdf, *rows())
            with self.assertRaises(ValueError):
                panel.load_hu_fig11_projection(result, panel.RESULT_SHA, root / "missing", *rows())
            source = root / "bad.pdf"
            source.write_bytes(pdf.read_bytes()[:-1] + b"x")
            with self.assertRaises(ValueError):
                panel.load_hu_fig11_projection(result, panel.RESULT_SHA, source, *rows())
            link = root / "linked.pdf"
            link.symlink_to(pdf)
            with self.assertRaises(ValueError):
                panel.load_hu_fig11_projection(result, panel.RESULT_SHA, link, *rows())

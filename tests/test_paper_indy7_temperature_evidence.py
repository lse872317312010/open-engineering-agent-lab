"""Actual Indy7 source-bound opt-in panel, with prior card and canonical joins preserved."""

import copy
import json
import os
import tempfile
import unittest
from pathlib import Path

from oeal.paper_experiments import catalog, load_manifest
from tools.workbench import paper_indy7_temperature_evidence as panel
from tools.workbench.paper_experiments import render_catalog


def rows():
    return (
        catalog(doi=panel.DOI)["entries"][0],
        next(r for r in load_manifest()["entries"] if r["doi"] == panel.DOI),
    )


class Indy7TemperaturePanelTests(unittest.TestCase):
    def test_canonical(self):
        c, m = rows()
        for a, b in (
            (dict(c, remaining_gate="fabricated"), m),
            (dict(c, queue_match="not_in_queue"), m),
            (c, dict(m, remaining_gate="fabricated")),
        ):
            with self.assertRaisesRegex(ValueError, "canonical"):
                panel.load_indy7_temperature_projection(
                    "missing", panel.RESULT_SHA, "missing", a, b
                )
        with self.assertRaisesRegex(ValueError, "reviewed"):
            panel.load_indy7_temperature_projection("missing", "0" * 64, "missing", c, m)
        self.assertNotIn("indy7-temperature-differential", render_catalog(catalog(doi=panel.DOI)))

    @unittest.skipUnless(
        os.getenv("OEAL_INDY7_TEMP_RESULT") and os.getenv("OEAL_INDY7_PDF"),
        "exact local inputs absent",
    )
    def test_actual_scope_and_prior(self):
        result = Path(os.environ["OEAL_INDY7_TEMP_RESULT"]).absolute()
        pdf = Path(os.environ["OEAL_INDY7_PDF"]).absolute()
        p = panel.load_indy7_temperature_projection(result, panel.RESULT_SHA, pdf, *rows())
        self.assertNotIn("source_display_sensitivity", p)
        self.assertEqual(len(p["comparisons"]), 36)
        s = panel.render_local_indy7_temperature(p)
        for phrase in (
            "21/21",
            "42/42",
            "2个深绿色",
            "8/36",
            "12/36",
            "22/42",
            "6.965143",
            "7.909245",
            "47.228658",
            "-59.893028",
            "-48.617749",
            "18/42",
            "0/42",
            "4,200个bristle",
            "真实动力学",
        ):
            self.assertIn(phrase, s)
        for phrase in (
            str(result),
            str(pdf),
            "<img",
            "<svg",
            "<script",
            "data:image",
            "raster_ranges",
        ):
            self.assertNotIn(phrase, s)
        doc = catalog(doi=panel.DOI)
        opts = dict(indy7_temperature_evidence=(result, panel.RESULT_SHA, pdf))
        self.assertIn(s, render_catalog(doc, **opts))
        index = render_catalog(doc, frontier_evidence_index=True, **opts)
        self.assertIn('data-frontier-index-doi="' + panel.DOI + '"', index)
        self.assertIn("4200个编译bristle保持", index)
        self.assertIn("36个温差配对保守盒8/36、12/36重叠", index)
        self.assertIn("本次未加载相应核验凭证", index)
        orig = copy.deepcopy(doc)
        joined = copy.deepcopy(doc)
        joined["queue_sha256"] = "a" * 64
        joined["entries"][0].update(
            queue_match="matched",
            queue_metadata=dict(
                doi=panel.DOI, title="Metadata only", year=2022, evidence_level="metadata_only"
            ),
        )
        self.assertIn("Metadata only", render_catalog(joined, **opts))
        self.assertEqual(joined["entries"][0]["queue_match"], "matched")
        joined["entries"][0]["remaining_gate"] = "fabricated"
        with self.assertRaisesRegex(ValueError, "differs"):
            render_catalog(joined, **opts)
        self.assertEqual(doc, orig)
        old = os.getenv("OEAL_INDY7_PRIOR_RESULT")
        if old:
            both = render_catalog(
                doc,
                **opts,
                indy7_evidence=(
                    Path(old),
                    "21435ecf4840529d99c45e2c7d724bc6375c136e6676f4c8e0aa4d811c5c8e81",
                    pdf,
                ),
            )
            self.assertIn(s, both)
            self.assertIn("Indy7", both)
            self.assertEqual(both.count("indy7-temperature-differential"), 1)
            old_only = render_catalog(
                doc,
                indy7_evidence=(
                    Path(old),
                    "21435ecf4840529d99c45e2c7d724bc6375c136e6676f4c8e0aa4d811c5c8e81",
                    pdf,
                ),
            )
            self.assertEqual(both.replace(s, ""), old_only)
        for field in ("original_scientific_acceptance", "hardware_acceptance"):
            altered = json.loads(result.read_bytes())
            altered[field] = True
            with self.assertRaises(ValueError):
                panel._aggregate(altered)
        altered = json.loads(result.read_bytes())
        altered["native"]["negative_steady_power_cases"]["literal"] = 0
        with self.assertRaises(ValueError):
            panel._aggregate(altered)

    @unittest.skipUnless(
        os.getenv("OEAL_INDY7_TEMP_RESULT") and os.getenv("OEAL_INDY7_PDF"),
        "exact local inputs absent",
    )
    def test_tamper(self):
        result = Path(os.environ["OEAL_INDY7_TEMP_RESULT"]).absolute()
        pdf = Path(os.environ["OEAL_INDY7_PDF"]).absolute()
        with tempfile.TemporaryDirectory() as td:
            root = Path(td).resolve()
            bad = root / "bad.json"
            bad.write_bytes(result.read_bytes() + b" ")
            link = root / "link.pdf"
            link.symlink_to(pdf)
            altered = root / "altered.pdf"
            altered.write_bytes(pdf.read_bytes()[:-1] + b"x")
            for r, p in (
                (bad, pdf),
                (result, link),
                (result, altered),
                (result, root / "missing.pdf"),
            ):
                with self.assertRaises(ValueError):
                    panel.load_indy7_temperature_projection(r, panel.RESULT_SHA, p, *rows())

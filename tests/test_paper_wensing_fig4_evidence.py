"""Wensing Fig4 additive historical evidence, old four cells unchanged."""

import copy
import json
import os
import re
import tempfile
import unittest
from pathlib import Path

from benchmarks.paper_inventory import classic_inventory
from oeal.paper_experiments import catalog, load_manifest
from tools.workbench import paper_wensing_fig4_evidence as panel
from tools.workbench.paper_experiments import render_catalog


def rows():
    return (
        next(r for r in classic_inventory()[0] if r["id"] == "8.2"),
        next(r for r in load_manifest()["entries"] if r["doi"] == panel.DOI.lower()),
        catalog(doi=panel.DOI.lower())["entries"][0],
    )


class WensingFig4PanelTests(unittest.TestCase):
    def test_canonical(self):
        for i in range(3):
            a = list(rows())
            a[i] = dict(a[i], forged=True)
            with self.assertRaisesRegex(ValueError, "canonical"):
                panel.load_wensing_fig4_projection("missing", panel.RESULT_SHA, "missing", *a)
        with self.assertRaisesRegex(ValueError, "reviewed"):
            panel.load_wensing_fig4_projection("missing", "0" * 64, "missing", *rows())
        doc = catalog()
        self.assertNotIn("wensing-fig4-modes", render_catalog(doc))
        opts = dict(wensing_fig4_evidence=("missing", "0" * 64, "missing"))
        with self.assertRaisesRegex(ValueError, "historical inventory"):
            render_catalog(doc, **opts)
        with self.assertRaisesRegex(ValueError, "reviewed Wensing"):
            render_catalog(doc, include_historical=True, **opts)

    @unittest.skipUnless(
        os.getenv("OEAL_WENSING_FIG4_RESULT") and os.getenv("OEAL_WENSING_PDF"),
        "private exact source and Fig4 aggregate absent",
    )
    def test_actual_binding_and_old_card(self):
        result = Path(os.environ["OEAL_WENSING_FIG4_RESULT"]).absolute()
        source = Path(os.environ["OEAL_WENSING_PDF"]).absolute()
        p = panel.load_wensing_fig4_projection(result, panel.RESULT_SHA, source, *rows())
        s = panel.render_local_wensing_fig4(p)
        for phrase in (
            "红虚线图例印ω̃1",
            "蓝虚线印ω̃2",
            "红高刚度Eq22",
            "蓝低刚度Eq21",
            "45/45",
            "0/45",
            "79.705558Hz",
            "79.880625Hz",
            "0.180625Hz",
            "严格原0.1Hz门槛仍未通过",
        ):
            self.assertIn(phrase, s)
        for phrase in (str(result), str(source), "<img", "<svg", "<script"):
            self.assertNotIn(phrase, s)
        doc = catalog()
        prior = copy.deepcopy(doc)
        opts = dict(wensing_fig4_evidence=(result, panel.RESULT_SHA, source))
        base = render_catalog(doc, include_historical=True)
        after = render_catalog(doc, include_historical=True, **opts)
        self.assertEqual(after.count("wensing-fig4-modes"), 1)
        article = r"<article\b[^>]*>.*?</article>"
        self.assertEqual(
            re.findall(article, after.replace(s, ""), re.S), re.findall(article, base, re.S)
        )
        self.assertEqual(doc, prior)
        old = os.getenv("OEAL_WENSING_FIG11_RESULT")
        if old:
            oldopts = dict(
                wensing_fig11_evidence=(
                    Path(old),
                    "ca8b99382dde4c79ecc8a639dbc1f4744e11aa67d841073e2a6b0222cb604b10",
                    source,
                )
            )
            both = render_catalog(doc, include_historical=True, **opts, **oldopts)
            self.assertEqual(
                both.replace(s, ""), render_catalog(doc, include_historical=True, **oldopts)
            )
        joined = copy.deepcopy(doc)
        joined["queue_sha256"] = "a" * 64
        for entry in joined["entries"]:
            entry["queue_match"] = "not_in_queue"
        row = next(r for r in joined["entries"] if r["doi"] == panel.DOI.lower())
        row.update(
            queue_match="matched",
            queue_metadata=dict(
                doi=panel.DOI.lower(),
                title="Metadata only",
                year=2016,
                evidence_level="metadata_only",
            ),
        )
        self.assertIn(s, render_catalog(joined, include_historical=True, **opts))
        self.assertEqual(row["queue_match"], "matched")
        row["remaining_gate"] = "fabricated"
        with self.assertRaisesRegex(ValueError, "differs"):
            render_catalog(joined, include_historical=True, **opts)
        for key in (
            "hardware_acceptance",
            "original_scientific_acceptance",
            "source_figure_has_sample_clock",
        ):
            r = json.loads(result.read_bytes())
            r[key] = True
            with self.assertRaises(ValueError):
                panel._aggregate(r)
        r = json.loads(result.read_bytes())
        r["dashed_legend_equation_disagreement"] = False
        with self.assertRaises(ValueError):
            panel._aggregate(r)

    @unittest.skipUnless(
        os.getenv("OEAL_WENSING_FIG4_RESULT") and os.getenv("OEAL_WENSING_PDF"),
        "private exact source and Fig4 aggregate absent",
    )
    def test_tamper(self):
        result = Path(os.environ["OEAL_WENSING_FIG4_RESULT"]).absolute()
        source = Path(os.environ["OEAL_WENSING_PDF"]).absolute()
        with tempfile.TemporaryDirectory() as td:
            root = Path(td).resolve()
            altered = root / "altered.json"
            altered.write_bytes(result.read_bytes() + b" ")
            link = root / "link.pdf"
            link.symlink_to(source)
            bad = root / "bad.pdf"
            bad.write_bytes(source.read_bytes()[:-1] + b"x")
            for r, p in (
                (altered, source),
                (result, link),
                (result, bad),
                (result, root / "missing"),
            ):
                with self.assertRaises(ValueError):
                    panel.load_wensing_fig4_projection(r, panel.RESULT_SHA, p, *rows())

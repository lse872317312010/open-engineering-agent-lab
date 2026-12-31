"""Ju actual aggregate opt-in, retaining prior card and default catalog."""

import copy
import json
import os
import tempfile
import unittest
from pathlib import Path

from oeal.paper_experiments import catalog, load_manifest
from tools.workbench import paper_ju_fuzzy_evidence as panel
from tools.workbench.paper_experiments import render_catalog


def rows():
    return (
        catalog(doi=panel.DOI)["entries"][0],
        next(r for r in load_manifest()["entries"] if r["doi"] == panel.DOI),
    )


class JuFuzzyPanelTests(unittest.TestCase):
    def test_canonical_and_default(self):
        c, m = rows()
        for a, b in (
            (dict(c, remaining_gate="fabricated"), m),
            (dict(c, queue_match="not_in_queue"), m),
            (c, dict(m, remaining_gate="fabricated")),
        ):
            with self.assertRaisesRegex(ValueError, "canonical"):
                panel.load_ju_fuzzy_projection("missing", panel.RESULT_SHA, "missing", a, b)
        with self.assertRaisesRegex(ValueError, "reviewed"):
            panel.load_ju_fuzzy_projection("missing", "0" * 64, "missing", c, m)
        self.assertNotIn("ju-fuzzy-pid-scope", render_catalog(catalog(doi=panel.DOI)))

    @unittest.skipUnless(
        os.getenv("OEAL_JU_FUZZY_RESULT") and os.getenv("OEAL_JU_PDF"),
        "reviewed local inputs absent",
    )
    def test_actual_scope_join_and_prior(self):
        result = Path(os.environ["OEAL_JU_FUZZY_RESULT"]).absolute()
        pdf = Path(os.environ["OEAL_JU_PDF"]).absolute()
        p = panel.load_ju_fuzzy_projection(result, panel.RESULT_SHA, pdf, *rows())
        s = panel.render_local_ju_fuzzy(p)
        for phrase in (
            "49/49",
            "169",
            "92,256",
            "8.734264s",
            "8.70211",
            "8.76642",
            "0.416398",
            "0.477700",
            "4.822793",
            "2250.00000",
            "37.161797",
            "4s 仍有越界",
            "1.22s",
            "右删失",
            "图10",
            "2000°/s",
            "不匹配原文恢复时间",
        ):
            self.assertIn(phrase, s)
        for phrase in (
            str(result),
            str(pdf),
            "<img",
            "<svg",
            "<script",
            "data:image",
            "runner_sha256",
        ):
            self.assertNotIn(phrase, s)
        doc = catalog(doi=panel.DOI)
        opts = dict(ju_fuzzy_evidence=(result, panel.RESULT_SHA, pdf))
        self.assertIn(s, render_catalog(doc, **opts))
        index = render_catalog(doc, frontier_evidence_index=True, **opts)
        self.assertIn('data-frontier-index-doi="' + panel.DOI + '"', index)
        self.assertIn("92256新RK4细分", index)
        self.assertIn("8.70211–8.76642s", index)
        self.assertIn("本次未加载相应核验凭证", index)
        original = copy.deepcopy(doc)
        joined = copy.deepcopy(doc)
        joined["queue_sha256"] = "a" * 64
        joined["entries"][0].update(
            queue_match="matched",
            queue_metadata=dict(
                doi=panel.DOI, title="Metadata only", year=2018, evidence_level="metadata_only"
            ),
        )
        page = render_catalog(joined, **opts)
        self.assertIn("Metadata only", page)
        self.assertIn(s, page)
        self.assertEqual(joined["entries"][0]["queue_match"], "matched")
        joined["entries"][0]["remaining_gate"] = "forged"
        with self.assertRaisesRegex(ValueError, "differs"):
            render_catalog(joined, **opts)
        self.assertEqual(doc, original)
        old = os.getenv("OEAL_JU_PRIOR_RESULT")
        if old:
            both = render_catalog(
                doc,
                **opts,
                ju_flexible_evidence=(
                    Path(old),
                    "b41d53b4e4a7c46687cb17086255c599ed7185b2a9757ef638dad8216aca2432",
                    pdf,
                ),
            )
            self.assertIn("柔性关节机器人模态验证", both)
            self.assertEqual(both.count("ju-fuzzy-pid-scope"), 1)
            self.assertIn(s, both)
        for field in ("original_scientific_acceptance", "hardware_acceptance"):
            altered = json.loads(result.read_bytes())
            altered[field] = True
            with self.assertRaises(ValueError):
                panel._aggregate(altered)
        altered = json.loads(result.read_bytes())
        altered["conditional_native"][0]["right_censored"] = False
        with self.assertRaises(ValueError):
            panel._aggregate(altered)

    @unittest.skipUnless(
        os.getenv("OEAL_JU_FUZZY_RESULT") and os.getenv("OEAL_JU_PDF"),
        "reviewed local inputs absent",
    )
    def test_source_tamper(self):
        result = Path(os.environ["OEAL_JU_FUZZY_RESULT"]).absolute()
        pdf = Path(os.environ["OEAL_JU_PDF"]).absolute()
        with tempfile.TemporaryDirectory() as t:
            root = Path(t).resolve()
            bad = root / "bad.json"
            bad.write_bytes(result.read_bytes() + b" ")
            linked = root / "link.pdf"
            linked.symlink_to(pdf)
            changed = root / "changed.pdf"
            changed.write_bytes(pdf.read_bytes()[:-1] + b"x")
            for r, p in (
                (bad, pdf),
                (result, root / "missing.pdf"),
                (result, linked),
                (result, changed),
            ):
                with self.assertRaises(ValueError):
                    panel.load_ju_fuzzy_projection(r, panel.RESULT_SHA, p, *rows())

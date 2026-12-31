"""Source-bound Lisiński Fig4 conditional aggregate and route admission."""

import copy
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from oeal.paper_experiments import catalog, load_manifest
from tools.workbench import paper_lisinski_fig4_evidence as panel
from tools.workbench.paper_experiments import render_catalog


def rows():
    return (
        catalog(doi=panel.DOI)["entries"][0],
        next(r for r in load_manifest()["entries"] if r["doi"] == panel.DOI),
    )


class LisinskiFig4Tests(unittest.TestCase):
    def test_direct_canonical_row_and_default(self):
        c, m = rows()
        for a, b in (
            (dict(c, remaining_gate="fabricated"), m),
            (dict(c, queue_match="not_in_queue"), m),
            (c, dict(m, remaining_gate="fabricated")),
        ):
            with self.assertRaisesRegex(ValueError, "canonical"):
                panel.load_lisinski_fig4_projection("missing", panel.RESULT_SHA, "missing", a, b)
        with self.assertRaisesRegex(ValueError, "reviewed"):
            panel.load_lisinski_fig4_projection("missing", "0" * 64, "missing", c, m)
        self.assertNotIn("lisinski-fig4-sweep", render_catalog(catalog(doi=panel.DOI)))

    @unittest.skipUnless(
        os.getenv("OEAL_LISINSKI_FIG4_RESULT") and os.getenv("OEAL_LISINSKI_FIG4_PDF"),
        "reviewed local inputs absent",
    )
    def test_actual_source_scope_and_join(self):
        result = Path(os.environ["OEAL_LISINSKI_FIG4_RESULT"]).absolute()
        source = Path(os.environ["OEAL_LISINSKI_FIG4_PDF"]).absolute()
        r = panel.load_lisinski_fig4_projection(result, panel.RESULT_SHA, source, *rows())
        s = panel.render_local_lisinski_fig4(r)
        for phrase in (
            "0.06366198",
            "0.5 rad",
            "rad·s⁻²",
            "rad²·s",
            "恒加速度",
            "式29",
            "5.357858e−8",
            "7.052618e−6",
            "37971",
            "37842",
            "排序相反",
            panel.RESULT_SHA,
        ):
            self.assertIn(phrase, s)
        for phrase in (str(result), str(source), "<svg", "<img", "<script", "data:image"):
            self.assertNotIn(phrase, s)
        doc = catalog(doi=panel.DOI)
        opts = {"lisinski_fig4_evidence": (result, panel.RESULT_SHA, source)}
        self.assertIn(s, render_catalog(doc, **opts))
        # Existing Fig6 route remains additive; do not load its raster in this test.
        mod = "tools.workbench.paper_lisinski_fig6_load_evidence"
        with (
            patch(mod + ".load_lisinski_fig6_load_projection", return_value={}),
            patch(mod + ".render_local_lisinski_fig6_load", return_value="<p>Fig6 fixture</p>"),
        ):
            both = render_catalog(doc, lisinski_fig6_evidence=("a", "b", "c", "d"), **opts)
            self.assertIn("<p>Fig6 fixture</p>", both)
            self.assertIn(s, both)

        joined = copy.deepcopy(doc)
        joined["queue_sha256"] = "a" * 64
        joined["entries"][0].update(
            queue_match="matched",
            queue_metadata=dict(
                doi=panel.DOI, title="Metadata only", year=2026, evidence_level="metadata_only"
            ),
        )
        page = render_catalog(joined, **opts)
        self.assertIn(s, page)
        self.assertIn("Metadata only", page)
        self.assertEqual(joined["entries"][0]["queue_match"], "matched")
        joined["entries"][0]["remaining_gate"] = "fabricated"
        with self.assertRaisesRegex(ValueError, "differs"):
            render_catalog(joined, **opts)
        for k in ("original_scientific_acceptance", "independent_hardware"):
            changed = copy.deepcopy(r)
            changed[k] = True
            with self.assertRaises(ValueError):
                panel._validate(changed)
        changed = copy.deepcopy(r)
        changed["rows"][7]["actual_iq_above5_ticks"] = 0
        with self.assertRaises(ValueError):
            panel._validate(changed)

    @unittest.skipUnless(
        os.getenv("OEAL_LISINSKI_FIG4_RESULT") and os.getenv("OEAL_LISINSKI_FIG4_PDF"),
        "reviewed local inputs absent",
    )
    def test_actual_source_tamper_missing_link(self):
        result = Path(os.environ["OEAL_LISINSKI_FIG4_RESULT"]).absolute()
        source = Path(os.environ["OEAL_LISINSKI_FIG4_PDF"]).absolute()
        with tempfile.TemporaryDirectory() as d:
            root = Path(d).resolve()
            changed = root / "changed.json"
            changed.write_bytes(result.read_bytes() + b" ")
            with self.assertRaises(ValueError):
                panel.load_lisinski_fig4_projection(changed, panel.RESULT_SHA, source, *rows())
            with self.assertRaises(ValueError):
                panel.load_lisinski_fig4_projection(
                    result, panel.RESULT_SHA, root / "missing", *rows()
                )
            bad = root / "bad.pdf"
            bad.write_bytes(source.read_bytes()[:-1] + b"x")
            with self.assertRaises(ValueError):
                panel.load_lisinski_fig4_projection(result, panel.RESULT_SHA, bad, *rows())
            linked = root / "link.pdf"
            linked.symlink_to(source)
            with self.assertRaises(ValueError):
                panel.load_lisinski_fig4_projection(result, panel.RESULT_SHA, linked, *rows())

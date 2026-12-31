"""Source-bound Kim Fig21 private summary; no carrier replay or raw source display."""

import copy
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from oeal.paper_experiments import catalog, load_manifest
from tools.workbench import paper_kim_fig21_evidence as panel
from tools.workbench.paper_experiments import render_catalog


def rows():
    return (
        catalog(doi=panel.DOI)["entries"][0],
        next(r for r in load_manifest()["entries"] if r["doi"] == panel.DOI),
    )


class KimFig21Tests(unittest.TestCase):
    def test_full_direct_row_and_default(self):
        c, m = rows()
        for a, b in (
            (dict(c, remaining_gate="fabricated"), m),
            (dict(c, queue_match="not_in_queue"), m),
            (c, dict(m, remaining_gate="fabricated")),
        ):
            with self.assertRaisesRegex(ValueError, "canonical"):
                panel.load_kim_fig21_projection("missing", panel.RESULT_SHA, "missing", a, b)
        with self.assertRaisesRegex(ValueError, "reviewed"):
            panel.load_kim_fig21_projection("missing", "0" * 64, "missing", c, m)
        self.assertNotIn("kim-fig21-angle", render_catalog(catalog(doi=panel.DOI)))

    @unittest.skipUnless(
        os.getenv("OEAL_KIM_ANGLE_RESULT") and os.getenv("OEAL_KIM_FIG21_PDF"),
        "reviewed local inputs absent",
    )
    def test_actual_scope_and_join(self):
        result = Path(os.environ["OEAL_KIM_ANGLE_RESULT"]).absolute()
        pdf = Path(os.environ["OEAL_KIM_FIG21_PDF"]).absolute()
        p = panel.load_kim_fig21_projection(result, panel.RESULT_SHA, pdf, *rows())
        self.assertNotIn("rows", p)
        self.assertEqual(len(p["groups"]), 16)
        s = panel.render_local_kim_fig21(p)
        for phrase in (
            "384/384",
            "6,528",
            "59,976",
            "0.495530",
            "0.495559",
            "0.492404",
            "−0.8/+0.8rad",
            "旧增量",
            "2Ts",
            "±90°",
            "408",
            "PLL",
            panel.RESULT_SHA,
        ):
            self.assertIn(phrase, s)
        for phrase in (
            str(result),
            str(pdf),
            "<img",
            "<svg",
            "<script",
            "data:image",
            "native_subholds",
            "first_us",
            "initial_actual_phase_deg",
        ):
            self.assertNotIn(phrase, s)
        doc = catalog(doi=panel.DOI)
        opts = {"kim_fig21_evidence": (result, panel.RESULT_SHA, pdf)}
        self.assertIn(s, render_catalog(doc, **opts))
        # Existing carrier panel remains additive, without requiring raw page assets here.
        mod = "tools.workbench.paper_kim_carrier_sequence_evidence"
        with (
            patch(mod + ".load_kim_carrier_sequence_projection", return_value={}),
            patch(
                mod + ".render_local_kim_carrier_sequence", return_value="<p>Carrier fixture</p>"
            ),
        ):
            both = render_catalog(
                doc, kim_carrier_sequence_evidence=("a", "b", "c", "d", "e"), **opts
            )
            self.assertIn("<p>Carrier fixture</p>", both)
            self.assertIn(s, both)
        raw = json.loads(result.read_bytes())
        for key in ("source_scientific_acceptance", "independent_hardware"):
            altered = copy.deepcopy(raw)
            altered[key] = True
            with self.assertRaises(ValueError):
                panel._aggregate(altered)
        altered = copy.deepcopy(raw)
        altered["rows"][0]["estimates"]["rec_mid_2Ts"]["pair_mean_rad"] = 0.0
        with self.assertRaises(ValueError):
            panel._aggregate(altered)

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

    @unittest.skipUnless(
        os.getenv("OEAL_KIM_ANGLE_RESULT") and os.getenv("OEAL_KIM_FIG21_PDF"),
        "reviewed local inputs absent",
    )
    def test_actual_source_tamper_missing_link(self):
        result = Path(os.environ["OEAL_KIM_ANGLE_RESULT"]).absolute()
        pdf = Path(os.environ["OEAL_KIM_FIG21_PDF"]).absolute()
        with tempfile.TemporaryDirectory() as d:
            root = Path(d).resolve()
            changed = root / "changed.json"
            changed.write_bytes(result.read_bytes() + b" ")
            with self.assertRaises(ValueError):
                panel.load_kim_fig21_projection(changed, panel.RESULT_SHA, pdf, *rows())
            with self.assertRaises(ValueError):
                panel.load_kim_fig21_projection(result, panel.RESULT_SHA, root / "missing", *rows())
            bad = root / "bad.pdf"
            bad.write_bytes(pdf.read_bytes()[:-1] + b"x")
            with self.assertRaises(ValueError):
                panel.load_kim_fig21_projection(result, panel.RESULT_SHA, bad, *rows())
            linked = root / "linked.pdf"
            linked.symlink_to(pdf)
            with self.assertRaises(ValueError):
                panel.load_kim_fig21_projection(result, panel.RESULT_SHA, linked, *rows())

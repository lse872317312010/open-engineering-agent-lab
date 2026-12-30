"""Supplemental paired Gao read-only projection, no solver calls."""

import hashlib
import json
import os
import tempfile
import unittest
from pathlib import Path

from test_paper_lc_evidence import PanelParser

from oeal.paper_experiments import catalog
from tools.workbench.paper_gao_paired_evidence import (
    DOI,
    ENTRY,
    REVIEWED_RESULT_SHA,
    _json,
    load_gao_paired_projection,
    render_local_gao_paired,
)


def row():
    return next(r for r in catalog()["entries"] if r["doi"] == DOI)


class GaoPairedPrivateUnitTests(unittest.TestCase):
    def test_duplicate(self):
        with self.assertRaisesRegex(ValueError, "duplicate"):
            _json(b'{"x":1,"x":2}')

    def test_unreviewed_result(self):
        with self.assertRaisesRegex(ValueError, "reviewed Gao paired result identity"):
            load_gao_paired_projection("missing", "0" * 64, "missing", row())

    def test_wrong_anchor(self):
        changed = row()
        changed["cohort_ref"]["id"] = "6.1"
        with self.assertRaisesRegex(ValueError, "catalog"):
            load_gao_paired_projection("missing", REVIEWED_RESULT_SHA, "missing", changed)


@unittest.skipUnless(
    os.getenv("OEAL_GAO_PAIRED_EVIDENCE_RESULT") and os.getenv("OEAL_GAO_PDF"),
    "actual reviewed Gao result and source PDF required",
)
class GaoPairedPrivateActualTests(unittest.TestCase):
    def setUp(self):
        self.result = Path(os.environ["OEAL_GAO_PAIRED_EVIDENCE_RESULT"]).resolve()
        self.pdf = Path(os.environ["OEAL_GAO_PDF"]).resolve()

    def load(self):
        return load_gao_paired_projection(self.result, REVIEWED_RESULT_SHA, self.pdf, row())

    def test_actual_panel(self):
        self.assertEqual(row()["entrypoint"]["path"], ENTRY)
        html = render_local_gao_paired(self.load())
        self.assertEqual(html, render_local_gao_paired(self.load()))
        for word in (
            "7 次轨迹 / 27622",
            "六组配对估计 / 各 161",
            "1.528",
            "1.437/0.931",
            "15.039/14.826",
            "14.677",
            "3.340e-07 rad/s",
            "5.684e-14‰",
            "完整原文数值复现及独立硬件门槛均未通过",
        ):
            self.assertIn(word, html)
        self.assertEqual(html.count("<tr>"), 15)
        self.assertEqual(html.count("<tr>"), html.count("</tr>"))
        for forbidden in ("<svg", "<polyline", "<img", str(self.pdf), str(self.result)):
            self.assertNotIn(forbidden, html)
        parser = PanelParser()
        parser.feed('<article id="gao">' + html + "</article>")
        self.assertEqual(parser.panels, ["gao"])
        self.assertFalse(parser.active)

    def test_wrong_entrypoint_or_source(self):
        changed = row()
        changed["entrypoint"]["sha256"] = "0" * 64
        with self.assertRaisesRegex(ValueError, "Fig2 entrypoint bytes"):
            load_gao_paired_projection(self.result, REVIEWED_RESULT_SHA, self.pdf, changed)
        with tempfile.TemporaryDirectory() as work:
            fake = Path(work) / "wrong.pdf"
            fake.write_bytes(b"wrong")
            with self.assertRaisesRegex(ValueError, "wrong original Gao PDF"):
                load_gao_paired_projection(self.result, REVIEWED_RESULT_SHA, fake, row())
            link = Path(work) / "linked.pdf"
            link.symlink_to(self.pdf)
            with self.assertRaisesRegex(ValueError, "linked Gao source"):
                load_gao_paired_projection(self.result, REVIEWED_RESULT_SHA, link, row())

    def test_resealed_or_linked_result(self):
        with tempfile.TemporaryDirectory() as work:
            fake = Path(work) / "changed.json"
            changed = json.loads(self.result.read_bytes())
            changed["hardware_acceptance"] = True
            raw = (json.dumps(changed, indent=2, sort_keys=True) + "\n").encode()
            fake.write_bytes(raw)
            with self.assertRaisesRegex(ValueError, "aggregate result identity"):
                load_gao_paired_projection(fake, REVIEWED_RESULT_SHA, self.pdf, row())
            with self.assertRaisesRegex(ValueError, "reviewed Gao paired result identity"):
                load_gao_paired_projection(fake, hashlib.sha256(raw).hexdigest(), self.pdf, row())
            link = Path(work) / "linked.json"
            link.symlink_to(self.result)
            with self.assertRaisesRegex(ValueError, "linked, escaped or missing"):
                load_gao_paired_projection(link, REVIEWED_RESULT_SHA, self.pdf, row())

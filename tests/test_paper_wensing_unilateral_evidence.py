"""Actual Wensing operator-local projection; no native model or solver execution."""

import hashlib
import json
import os
import tempfile
import unittest
from pathlib import Path

from test_paper_lc_evidence import PanelParser

from tools.workbench.paper_wensing_unilateral_evidence import (
    DOI,
    ENTRY,
    MODULE,
    REVIEWED_CODE_SHA,
    REVIEWED_RESULT_SHA,
    _json,
    load_wensing_unilateral_projection,
    render_local_wensing_unilateral,
)


def row():
    return dict(
        doi=DOI,
        intake_cohort="classic36",
        input_policy="operator_local",
        cohort_ref=dict(group="classic", id="8.2"),
        entrypoint=dict(path=ENTRY, module=MODULE, sha256=REVIEWED_CODE_SHA),
    )


class WensingUnilateralPanelUnitTests(unittest.TestCase):
    def test_duplicate(self):
        with self.assertRaisesRegex(ValueError, "duplicate"):
            _json(b'{"a":1,"a":2}')

    def test_unreviewed_hash(self):
        with self.assertRaisesRegex(ValueError, "reviewed Wensing result identity"):
            load_wensing_unilateral_projection("missing", "0" * 64, "missing", row())

    def test_wrong_cohort(self):
        changed = row()
        changed["cohort_ref"]["id"] = "8.3"
        with self.assertRaisesRegex(ValueError, "catalog"):
            load_wensing_unilateral_projection("missing", REVIEWED_RESULT_SHA, "missing", changed)


@unittest.skipUnless(
    os.getenv("OEAL_WENSING_EVIDENCE_RESULT") and os.getenv("OEAL_WENSING_PDF"),
    "actual reviewed Wensing result and author proof required",
)
class WensingUnilateralPanelActualTests(unittest.TestCase):
    def setUp(self):
        self.result = Path(os.environ["OEAL_WENSING_EVIDENCE_RESULT"]).resolve()
        self.pdf = Path(os.environ["OEAL_WENSING_PDF"]).resolve()

    def load(self):
        return load_wensing_unilateral_projection(self.result, REVIEWED_RESULT_SHA, self.pdf, row())

    def test_actual_panel(self):
        page = render_local_wensing_unilateral(self.load())
        self.assertEqual(page, render_local_wensing_unilateral(self.load()))
        for word in (
            "20 组 / 275000",
            "2031.733109",
            "2031.714511",
            "2031.732623",
            "-1953.848",
            "153.904",
            "210.210814",
            "210.211091",
            "210.210853",
            "0.277544",
            "0.039258",
            "0.997303",
            "7.693e-05",
            "完整原文数值复现及独立硬件门槛均未通过",
        ):
            self.assertIn(word, page)
        self.assertEqual(page.count("<tr>"), 21)
        self.assertEqual(page.count("<tr>"), page.count("</tr>"))
        for forbidden in ("<svg", "<polyline", "<img", str(self.pdf), str(self.result)):
            self.assertNotIn(forbidden, page)
        parser = PanelParser()
        parser.feed('<article id="wensing">' + page + "</article>")
        self.assertEqual(parser.panels, ["wensing"])
        self.assertFalse(parser.active)

    def test_wrong_code_or_source(self):
        changed = row()
        changed["entrypoint"]["sha256"] = "0" * 64
        with self.assertRaisesRegex(ValueError, "entrypoint bytes"):
            load_wensing_unilateral_projection(self.result, REVIEWED_RESULT_SHA, self.pdf, changed)
        with tempfile.TemporaryDirectory() as work:
            fake = Path(work) / "wrong.pdf"
            fake.write_bytes(b"wrong")
            with self.assertRaisesRegex(ValueError, "wrong original Wensing"):
                load_wensing_unilateral_projection(self.result, REVIEWED_RESULT_SHA, fake, row())
            link = Path(work) / "linked.pdf"
            link.symlink_to(self.pdf)
            with self.assertRaisesRegex(ValueError, "linked Wensing author proof"):
                load_wensing_unilateral_projection(self.result, REVIEWED_RESULT_SHA, link, row())

    def test_resealed_or_linked_result(self):
        with tempfile.TemporaryDirectory() as work:
            fake = Path(work) / "changed.json"
            changed = json.loads(self.result.read_bytes())
            changed["hardware_acceptance"] = True
            raw = (json.dumps(changed, indent=2, sort_keys=True) + "\n").encode()
            fake.write_bytes(raw)
            with self.assertRaisesRegex(ValueError, "aggregate result identity"):
                load_wensing_unilateral_projection(fake, REVIEWED_RESULT_SHA, self.pdf, row())
            with self.assertRaisesRegex(ValueError, "reviewed Wensing result identity"):
                load_wensing_unilateral_projection(
                    fake, hashlib.sha256(raw).hexdigest(), self.pdf, row()
                )
            link = Path(work) / "linked.json"
            link.symlink_to(self.result)
            with self.assertRaisesRegex(ValueError, "linked, escaped or missing"):
                load_wensing_unilateral_projection(link, REVIEWED_RESULT_SHA, self.pdf, row())

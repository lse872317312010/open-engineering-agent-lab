"""Actual Han full ADRC private aggregate projection, no model execution."""

import hashlib
import json
import os
import tempfile
import unittest
from pathlib import Path

from test_paper_lc_evidence import PanelParser

from tools.workbench.paper_han_full_adrc_evidence import (
    DOI,
    ENTRY,
    MODULE,
    REVIEWED_CODE_SHA,
    REVIEWED_RESULT_SHA,
    _json,
    load_han_full_adrc_projection,
    render_local_han_full_adrc,
)


def row():
    return dict(
        doi=DOI,
        input_policy="operator_local",
        intake_cohort="classic36",
        cohort_ref=dict(group="classic", id="2.4"),
        entrypoint=dict(path=ENTRY, module=MODULE, sha256=REVIEWED_CODE_SHA),
    )


class HanFullPrivateUnitTests(unittest.TestCase):
    def test_duplicate(self):
        with self.assertRaisesRegex(ValueError, "duplicate"):
            _json(b'{"x":1,"x":2}')

    def test_unreviewed_result(self):
        with self.assertRaisesRegex(ValueError, "reviewed Han ADRC result identity"):
            load_han_full_adrc_projection("missing", "0" * 64, "missing", row())

    def test_wrong_cohort(self):
        changed = row()
        changed["cohort_ref"]["id"] = "2.3"
        with self.assertRaisesRegex(ValueError, "catalog"):
            load_han_full_adrc_projection("missing", REVIEWED_RESULT_SHA, "missing", changed)


@unittest.skipUnless(
    os.getenv("OEAL_HAN_FULL_EVIDENCE_RESULT") and os.getenv("OEAL_HAN_PDF"),
    "actual reviewed Han result and exact PDF required",
)
class HanFullPrivateActualTests(unittest.TestCase):
    def setUp(self):
        self.result = Path(os.environ["OEAL_HAN_FULL_EVIDENCE_RESULT"]).resolve()
        self.pdf = Path(os.environ["OEAL_HAN_PDF"]).resolve()

    def load(self):
        return load_han_full_adrc_projection(self.result, REVIEWED_RESULT_SHA, self.pdf, row())

    def test_actual_panel(self):
        panel = render_local_han_full_adrc(self.load())
        self.assertEqual(panel, render_local_han_full_adrc(self.load()))
        for word in (
            "16 组 / 65206 控制拍 / 65222",
            "0.220348",
            "0.490207",
            "0.741480",
            "27.889877",
            "30.983803",
            "3895",
            "1104",
            "1019.017196",
            "2.412 s",
            "0.225650",
            "104.652503",
            "2.571e-13",
            "6.935e-12",
            "完整原文数值复现及独立硬件门槛均未通过",
        ):
            self.assertIn(word, panel)
        self.assertEqual(panel.count("<tr>"), 17)
        self.assertEqual(panel.count("<tr>"), panel.count("</tr>"))
        for forbidden in ("<svg", "<polyline", "<img", str(self.pdf), str(self.result)):
            self.assertNotIn(forbidden, panel)
        parser = PanelParser()
        parser.feed('<article id="han">' + panel + "</article>")
        self.assertEqual(parser.panels, ["han"])
        self.assertFalse(parser.active)

    def test_wrong_code_and_source(self):
        changed = row()
        changed["entrypoint"]["sha256"] = "0" * 64
        with self.assertRaisesRegex(ValueError, "entrypoint bytes"):
            load_han_full_adrc_projection(self.result, REVIEWED_RESULT_SHA, self.pdf, changed)
        with tempfile.TemporaryDirectory() as work:
            fake = Path(work) / "wrong.pdf"
            fake.write_bytes(b"wrong")
            with self.assertRaisesRegex(ValueError, "wrong original Han PDF"):
                load_han_full_adrc_projection(self.result, REVIEWED_RESULT_SHA, fake, row())
            link = Path(work) / "linked.pdf"
            link.symlink_to(self.pdf)
            with self.assertRaisesRegex(ValueError, "linked Han source"):
                load_han_full_adrc_projection(self.result, REVIEWED_RESULT_SHA, link, row())

    def test_resealed_and_linked_result(self):
        with tempfile.TemporaryDirectory() as work:
            fake = Path(work) / "modified.json"
            changed = json.loads(self.result.read_bytes())
            changed["hardware_acceptance"] = True
            raw = (json.dumps(changed, indent=2, sort_keys=True) + "\n").encode()
            fake.write_bytes(raw)
            with self.assertRaisesRegex(ValueError, "aggregate result identity"):
                load_han_full_adrc_projection(fake, REVIEWED_RESULT_SHA, self.pdf, row())
            with self.assertRaisesRegex(ValueError, "reviewed Han ADRC result identity"):
                load_han_full_adrc_projection(
                    fake, hashlib.sha256(raw).hexdigest(), self.pdf, row()
                )
            link = Path(work) / "linked.json"
            link.symlink_to(self.result)
            with self.assertRaisesRegex(ValueError, "linked, escaped or missing"):
                load_han_full_adrc_projection(link, REVIEWED_RESULT_SHA, self.pdf, row())

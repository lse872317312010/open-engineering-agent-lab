"""Private LuGre reviewed aggregate projection, no model execution."""

import hashlib
import json
import os
import tempfile
import unittest
from pathlib import Path

from test_paper_lc_evidence import PanelParser

from tools.workbench.paper_lugre_velocity_evidence import (
    DOI,
    ENTRY,
    REVIEWED_CODE_SHA,
    REVIEWED_RESULT_SHA,
    _json,
    load_lugre_velocity_projection,
    render_local_lugre_velocity,
)


def row():
    return dict(
        doi=DOI,
        input_policy="operator_local",
        intake_cohort="classic36",
        cohort_ref=dict(group="classic", id="6.1"),
        entrypoint=dict(
            path=ENTRY, module="benchmarks.classic_lugre_velocity", sha256=REVIEWED_CODE_SHA
        ),
    )


class LuGrePrivateUnitTests(unittest.TestCase):
    def test_duplicate(self):
        with self.assertRaisesRegex(ValueError, "duplicate"):
            _json(b'{"a":1,"a":2}')

    def test_unreviewed_hash_rejected(self):
        with self.assertRaisesRegex(ValueError, "reviewed LuGre result identity"):
            load_lugre_velocity_projection("missing", "0" * 64, "missing", row())

    def test_wrong_cohort(self):
        changed = row()
        changed["cohort_ref"]["id"] = "6.2"
        with self.assertRaisesRegex(ValueError, "catalog"):
            load_lugre_velocity_projection("missing", REVIEWED_RESULT_SHA, "missing", changed)


@unittest.skipUnless(
    os.getenv("OEAL_LUGRE_EVIDENCE_RESULT") and os.getenv("OEAL_LUGRE_PDF"),
    "actual reviewed LuGre result and PDF required",
)
class LuGrePrivateActualTests(unittest.TestCase):
    def setUp(self):
        self.result = Path(os.environ["OEAL_LUGRE_EVIDENCE_RESULT"]).resolve()
        self.pdf = Path(os.environ["OEAL_LUGRE_PDF"]).resolve()

    def load(self):
        return load_lugre_velocity_projection(self.result, REVIEWED_RESULT_SHA, self.pdf, row())

    def test_reviewed_panel(self):
        panel = render_local_lugre_velocity(self.load())
        self.assertEqual(panel, render_local_lugre_velocity(self.load()))
        for word in (
            "10 组 / 330000",
            "42.173",
            "248.990",
            "911.840",
            "3.818",
            "-0.020000",
            "5.90 倍",
            "22.32 倍",
            "5.759e-11",
            "6.617e-24",
            "6.661e-16",
            "1.372e-19",
            "完整原文数值复现及独立硬件门槛均未通过",
        ):
            self.assertIn(word, panel)
        self.assertEqual(panel.count("<tr>"), 11)
        self.assertEqual(panel.count("<tr>"), panel.count("</tr>"))
        for forbidden in ("<svg", "<polyline", "<img", str(self.pdf), str(self.result)):
            self.assertNotIn(forbidden, panel)
        parser = PanelParser()
        parser.feed('<article id="lugre">' + panel + "</article>")
        self.assertEqual(parser.panels, ["lugre"])
        self.assertFalse(parser.active)

    def test_wrong_code_and_source(self):
        changed = row()
        changed["entrypoint"]["sha256"] = "0" * 64
        with self.assertRaisesRegex(ValueError, "entrypoint bytes"):
            load_lugre_velocity_projection(self.result, REVIEWED_RESULT_SHA, self.pdf, changed)
        with tempfile.TemporaryDirectory() as work:
            fake = Path(work) / "fake.pdf"
            fake.write_bytes(b"wrong PDF")
            with self.assertRaisesRegex(ValueError, "wrong original LuGre PDF"):
                load_lugre_velocity_projection(self.result, REVIEWED_RESULT_SHA, fake, row())
            linked = Path(work) / "linked.pdf"
            linked.symlink_to(self.pdf)
            with self.assertRaisesRegex(ValueError, "linked LuGre PDF"):
                load_lugre_velocity_projection(self.result, REVIEWED_RESULT_SHA, linked, row())

    def test_resealed_or_linked_aggregate_rejected(self):
        with tempfile.TemporaryDirectory() as work:
            changed = Path(work) / "modified.json"
            data = json.loads(self.result.read_bytes())
            data["hardware_acceptance"] = True
            raw = (json.dumps(data, indent=2, sort_keys=True) + "\n").encode()
            changed.write_bytes(raw)
            with self.assertRaisesRegex(ValueError, "aggregate result identity"):
                load_lugre_velocity_projection(changed, REVIEWED_RESULT_SHA, self.pdf, row())
            with self.assertRaisesRegex(ValueError, "reviewed LuGre result identity"):
                load_lugre_velocity_projection(
                    changed, hashlib.sha256(raw).hexdigest(), self.pdf, row()
                )
            linked = Path(work) / "linked.json"
            linked.symlink_to(self.result)
            with self.assertRaisesRegex(ValueError, "linked, escaped or missing"):
                load_lugre_velocity_projection(linked, REVIEWED_RESULT_SHA, self.pdf, row())

"""Private Wu measured-summary and native conditional result projection tests."""

import json
import os
import tempfile
import unittest
from pathlib import Path

from test_paper_lc_evidence import PanelParser

from benchmarks import frontier_wu_hrpwm as w
from tools.workbench.paper_wu_hrpwm_evidence import (
    DOI,
    ENTRY,
    REVIEWED_RESULT_SHA,
    _json,
    load_wu_hrpwm_projection,
    render_local_wu_hrpwm,
)


def catalog_row():
    return dict(
        doi=DOI,
        input_policy="operator_local",
        intake_cohort="frontier_dec30",
        entrypoint=dict(path=ENTRY, sha256=w.sha(Path(w.__file__).read_bytes())),
    )


class WuHRPWMEvidenceUnitTests(unittest.TestCase):
    def test_duplicate_key(self):
        with self.assertRaisesRegex(ValueError, "duplicate"):
            _json(b'{"x":0,"x":1}')

    def test_wrong_reviewed_hash_rejected_before_files(self):
        with self.assertRaisesRegex(ValueError, "reviewed Wu result identity"):
            load_wu_hrpwm_projection("not-present", "0" * 64, "not-present", catalog_row())


@unittest.skipUnless(
    os.getenv("OEAL_WU_HRPWM_EVIDENCE_RESULT") and os.getenv("OEAL_WU_HRPWM_PDF"),
    "actual pinned Wu source/result required",
)
class WuHRPWMEvidenceActualTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.result = Path(os.environ["OEAL_WU_HRPWM_EVIDENCE_RESULT"]).resolve()
        cls.pdf = Path(os.environ["OEAL_WU_HRPWM_PDF"]).resolve()

    def load(self):
        return load_wu_hrpwm_projection(self.result, REVIEWED_RESULT_SHA, self.pdf, catalog_row())

    def test_actual_panel(self):
        data = self.load()
        page = render_local_wu_hrpwm(data)
        self.assertEqual(page, render_local_wu_hrpwm(self.load()))
        self.assertIn("15982 个命令", page)
        self.assertIn("926552 个边界位", page)
        self.assertIn("9988 个命令", page)
        self.assertIn("19.125 µs", page)
        self.assertIn("25.0 µs", page)
        self.assertIn("65.91%", page)
        self.assertIn("-800.00</td><td>-800.01</td><td>-800.01", page)
        self.assertIn("0.118016", page)
        self.assertIn("完整原文闭环复现及独立硬件门槛均未通过", page)
        self.assertEqual(page.count("<tr>"), 41)
        self.assertEqual(page.count("<tr>"), page.count("</tr>"))
        self.assertNotIn("<polyline", page)
        self.assertNotIn("<img", page)
        self.assertNotIn(str(self.pdf), page)
        parser = PanelParser()
        parser.feed('<article id="wu">' + page + "</article>")
        self.assertEqual(parser.panels, ["wu"])
        self.assertFalse(parser.active)

    def test_wrong_entrypoint_and_resealed_report(self):
        row = catalog_row()
        row["entrypoint"]["sha256"] = "0" * 64
        with self.assertRaisesRegex(ValueError, "entrypoint bytes"):
            load_wu_hrpwm_projection(self.result, REVIEWED_RESULT_SHA, self.pdf, row)
        with tempfile.TemporaryDirectory() as d:
            result = Path(d) / "wrong.json"
            report = json.loads(self.result.read_bytes())
            report["original_closed_loop_acceptance"] = True
            raw = (json.dumps(report, sort_keys=True, allow_nan=False) + "\n").encode()
            result.write_bytes(raw)
            with self.assertRaisesRegex(ValueError, "aggregate result identity"):
                load_wu_hrpwm_projection(result, REVIEWED_RESULT_SHA, self.pdf, catalog_row())
            with self.assertRaisesRegex(ValueError, "reviewed Wu result identity"):
                load_wu_hrpwm_projection(result, w.sha(raw), self.pdf, catalog_row())

    def test_wrong_or_linked_source(self):
        with tempfile.TemporaryDirectory() as d:
            fake = Path(d) / "wrong.pdf"
            fake.write_bytes(b"wrong")
            with self.assertRaisesRegex(ValueError, "wrong original PDF"):
                load_wu_hrpwm_projection(self.result, REVIEWED_RESULT_SHA, fake, catalog_row())
            link = Path(d) / "linked.pdf"
            link.symlink_to(self.pdf)
            with self.assertRaisesRegex(ValueError, "linked Wu source"):
                load_wu_hrpwm_projection(self.result, REVIEWED_RESULT_SHA, link, catalog_row())

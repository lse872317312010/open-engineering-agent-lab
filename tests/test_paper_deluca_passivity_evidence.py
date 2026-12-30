import json
import os
import tempfile
import unittest
from pathlib import Path

from tools.workbench import paper_deluca_passivity_evidence as m

ROOT = Path(__file__).resolve().parents[1]
ROW = next(
    r
    for r in json.loads((ROOT / "docs/classic-paper-roster.json").read_text())["rows"]
    if r["id"] == "8.5"
)


class DeLucaPanelTests(unittest.TestCase):
    def test_wrong_row(self):
        with self.assertRaises(ValueError):
            m.load_deluca_passivity_projection(
                "/missing", m.RESULT_SHA, "/missing", dict(ROW, id="8.3")
            )

    def test_wrong_result_digest(self):
        with self.assertRaises(ValueError):
            m.load_deluca_passivity_projection("/missing", "0" * 64, "/missing", ROW)

    @unittest.skipUnless(
        os.getenv("OEAL_DELUCA_PASSIVITY_RESULT") and os.getenv("OEAL_DELUCA_PDF"),
        "exact raw source and reviewed aggregate absent",
    )
    def test_actual(self):
        p = m.load_deluca_passivity_projection(
            os.environ["OEAL_DELUCA_PASSIVITY_RESULT"],
            m.RESULT_SHA,
            os.environ["OEAL_DELUCA_PDF"],
            ROW,
        )
        html = m.render_local_deluca_passivity(p)
        for value in (
            "30000",
            "4.802",
            "3.949",
            "1798",
            "1907",
            "DDθ≥",
            "不等于轨迹不稳定",
            "未通过",
        ):
            self.assertIn(value, html)
        self.assertNotIn(os.environ["OEAL_DELUCA_PDF"], html)
        with tempfile.TemporaryDirectory() as d:
            wrong = Path(d) / "file.pdf"
            wrong.write_bytes(b"wrong")
            with self.assertRaises(ValueError):
                m.load_deluca_passivity_projection(
                    os.environ["OEAL_DELUCA_PASSIVITY_RESULT"], m.RESULT_SHA, wrong, ROW
                )

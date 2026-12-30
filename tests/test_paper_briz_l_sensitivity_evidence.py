import json
import os
import tempfile
import unittest
from pathlib import Path

from tools.workbench import paper_briz_l_sensitivity_evidence as m

ROOT = Path(__file__).resolve().parents[1]
ROW = next(
    r
    for r in json.loads((ROOT / "docs/classic-paper-roster.json").read_text())["rows"]
    if r["id"] == "5.1"
)


class BrizSensitivityPanelTests(unittest.TestCase):
    def test_wrong_entry(self):
        with self.assertRaises(ValueError):
            m.load_briz_l_sensitivity_projection(
                "/missing", m.RESULT_SHA, "/missing", dict(ROW, id="5.5")
            )

    def test_wrong_result(self):
        with self.assertRaises(ValueError):
            m.load_briz_l_sensitivity_projection("/missing", "0" * 64, "/missing", ROW)

    @unittest.skipUnless(
        os.getenv("OEAL_BRIZ_SENSITIVITY_RESULT") and os.getenv("OEAL_BRIZ_PDF"),
        "exact source and reviewed aggregate absent",
    )
    def test_actual(self):
        p = m.load_briz_l_sensitivity_projection(
            os.environ["OEAL_BRIZ_SENSITIVITY_RESULT"],
            m.RESULT_SHA,
            os.environ["OEAL_BRIZ_PDF"],
            ROW,
        )
        html = m.render_local_briz_l_sensitivity(p)
        for v in ("120000", "0.836", "2.014", "0.25344", "0.11176", "379", "不符", "未通过"):
            self.assertIn(v, html)
        self.assertNotIn(os.environ["OEAL_BRIZ_PDF"], html)
        with tempfile.TemporaryDirectory() as d:
            wrong = Path(d) / "wrong.pdf"
            wrong.write_bytes(b"wrong")
            with self.assertRaises(ValueError):
                m.load_briz_l_sensitivity_projection(
                    os.environ["OEAL_BRIZ_SENSITIVITY_RESULT"], m.RESULT_SHA, wrong, ROW
                )

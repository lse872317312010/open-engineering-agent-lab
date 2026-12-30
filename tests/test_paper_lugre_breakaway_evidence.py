import json
import os
import tempfile
import unittest
from pathlib import Path

from tools.workbench import paper_lugre_breakaway_evidence as m

ROOT = Path(__file__).resolve().parents[1]
ROW = next(
    r
    for r in json.loads((ROOT / "src/oeal/data/paper-experiments.json").read_text())["entries"]
    if r["doi"] == m.DOI
)


class LuGreBreakawayPanelTests(unittest.TestCase):
    def test_wrong_entry(self):
        with self.assertRaises(ValueError):
            m.load_lugre_breakaway_projection(
                "/missing", m.RESULT_SHA, "/missing", dict(ROW, doi="other")
            )

    def test_wrong_result(self):
        with self.assertRaises(ValueError):
            m.load_lugre_breakaway_projection("/missing", "0" * 64, "/missing", ROW)

    @unittest.skipUnless(
        os.getenv("OEAL_LUGRE_BREAKAWAY_RESULT") and os.getenv("OEAL_LUGRE_PDF"),
        "exact source and reviewed aggregate absent",
    )
    def test_actual(self):
        p = m.load_lugre_breakaway_projection(
            os.environ["OEAL_LUGRE_BREAKAWAY_RESULT"],
            m.RESULT_SHA,
            os.environ["OEAL_LUGRE_PDF"],
            ROW,
        )
        html = m.render_local_lugre_breakaway(p)
        for v in ("52227", "1.3953", "1.3942", "0/12、2/12、4/12、1/12", "未通过"):
            self.assertIn(v, html)
        self.assertEqual(html.count("<tr>"), 13)
        self.assertNotIn(os.environ["OEAL_LUGRE_PDF"], html)
        with tempfile.TemporaryDirectory() as d:
            wrong = Path(d) / "wrong.pdf"
            wrong.write_bytes(b"wrong")
            with self.assertRaises(ValueError):
                m.load_lugre_breakaway_projection(
                    os.environ["OEAL_LUGRE_BREAKAWAY_RESULT"], m.RESULT_SHA, wrong, ROW
                )

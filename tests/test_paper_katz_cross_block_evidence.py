import json
import os
import tempfile
import unittest
from pathlib import Path

from tools.workbench import paper_katz_cross_block_evidence as m

ROOT = Path(__file__).resolve().parents[1]
ROW = next(
    r
    for r in json.loads((ROOT / "docs/classic-paper-roster.json").read_text())["rows"]
    if r["id"] == "8.3"
)


class KatzCrossBlockPanelTests(unittest.TestCase):
    def test_wrong_row(self):
        with self.assertRaises(ValueError):
            m.load_katz_cross_block_projection("/missing", m.RESULT_SHA, dict(ROW, id="8.5"))

    def test_wrong_result(self):
        with self.assertRaises(ValueError):
            m.load_katz_cross_block_projection("/missing", "0" * 64, ROW)

    @unittest.skipUnless(os.getenv("OEAL_KATZ_CROSS_BLOCK_RESULT"), "reviewed aggregate absent")
    def test_actual(self):
        p = m.load_katz_cross_block_projection(
            os.environ["OEAL_KATZ_CROSS_BLOCK_RESULT"], m.RESULT_SHA, ROW
        )
        html = m.render_local_katz_cross_block(p)
        for v in (
            "2632/21380",
            "2838/20256",
            "4/21380",
            "3/20256",
            "5.491",
            "8.537",
            "25410",
            "183.864",
            "230.084",
            "无连续区间",
            "未通过",
        ):
            self.assertIn(v, html)
        self.assertFalse(p["local_author_checked"])
        self.assertNotIn(os.environ["OEAL_KATZ_CROSS_BLOCK_RESULT"], html)

    @unittest.skipUnless(
        os.getenv("OEAL_KATZ_CROSS_BLOCK_RESULT") and os.getenv("OEAL_KATZ_AUTHOR_REPO"),
        "author checkout absent",
    )
    def test_actual_author(self):
        p = m.load_katz_cross_block_projection(
            os.environ["OEAL_KATZ_CROSS_BLOCK_RESULT"],
            m.RESULT_SHA,
            ROW,
            os.environ["OEAL_KATZ_AUTHOR_REPO"],
        )
        html = m.render_local_katz_cross_block(p)
        self.assertTrue(p["local_author_checked"])
        self.assertNotIn(os.environ["OEAL_KATZ_AUTHOR_REPO"], html)
        with tempfile.TemporaryDirectory() as d, self.assertRaises(ValueError):
            m.load_katz_cross_block_projection(
                os.environ["OEAL_KATZ_CROSS_BLOCK_RESULT"], m.RESULT_SHA, ROW, d
            )

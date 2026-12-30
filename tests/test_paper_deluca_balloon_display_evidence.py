import os
import tempfile
import unittest
from pathlib import Path

from benchmarks.paper_inventory import classic_inventory
from tools.workbench import paper_deluca_balloon_display_evidence as m
from tools.workbench import paper_deluca_passivity_evidence as old


def row():
    return next(a for a in classic_inventory()[0] if a["id"] == "8.5")


class DeLucaDisplayPanelTest(unittest.TestCase):
    def test_wrong_historical(self):
        bad = dict(row(), hardware_gate="verified")
        with self.assertRaisesRegex(ValueError, "historical"):
            m.load_deluca_balloon_display_projection("/missing", m.RESULT_SHA, "/missing", bad)
        with self.assertRaisesRegex(ValueError, "historical"):
            m.load_deluca_balloon_display_projection(
                "/missing", m.RESULT_SHA, "/missing", {"id": "8.5"}
            )

    def test_wrong_result(self):
        with self.assertRaises(ValueError):
            m.load_deluca_balloon_display_projection("/missing", "0" * 64, "/missing", row())

    @unittest.skipUnless(
        os.getenv("OEAL_DELUCA_DISPLAY_RESULT") and os.getenv("OEAL_DELUCA_PDF"),
        "exact operator-local source/result absent",
    )
    def test_actual(self):
        result = os.environ["OEAL_DELUCA_DISPLAY_RESULT"]
        pdf = os.environ["OEAL_DELUCA_PDF"]
        p = m.load_deluca_balloon_display_projection(result, m.RESULT_SHA, pdf, row())
        html = m.render_local_deluca_balloon_display(p)
        self.assertEqual(html, m.render_local_deluca_balloon_display(p))
        self.assertEqual(html.count("<tr>"), 7)
        for v in (
            "35.78922",
            "32.95841",
            "656/660",
            "残差不是接触转矩",
            "代理不是碰撞功",
            "策略1/4未量化",
            "未提供而非0",
        ):
            self.assertIn(v, html)
        self.assertNotIn(result, html)
        self.assertNotIn(pdf, html)
        self.assertNotIn("<img", html)
        self.assertNotIn("<svg", html)
        with tempfile.TemporaryDirectory() as td:
            wrong = Path(td) / "wrong.pdf"
            wrong.write_bytes(b"bad")
            with self.assertRaises(ValueError):
                m.load_deluca_balloon_display_projection(result, m.RESULT_SHA, wrong, row())
            bad = Path(td) / "wrong.json"
            bad.write_bytes(Path(result).read_bytes() + b" ")
            with self.assertRaises(ValueError):
                m.load_deluca_balloon_display_projection(bad, m.RESULT_SHA, pdf, row())
            alias = Path(td) / "alias.pdf"
            alias.symlink_to(Path(pdf).resolve())
            with self.assertRaises(ValueError):
                m.load_deluca_balloon_display_projection(result, m.RESULT_SHA, alias, row())

    @unittest.skipUnless(
        os.getenv("OEAL_DELUCA_PASSIVITY_RESULT") and os.getenv("OEAL_DELUCA_PDF"),
        "exact prior local evidence absent",
    )
    def test_prior_preserved(self):
        args = (
            os.environ["OEAL_DELUCA_PASSIVITY_RESULT"],
            old.RESULT_SHA,
            os.environ["OEAL_DELUCA_PDF"],
            row(),
        )
        html = old.render_local_deluca_passivity(old.load_deluca_passivity_projection(*args))
        self.assertIn("标量储能条件补充", html)
        self.assertNotIn("Fig.3–6 气球实验显示补充", html)

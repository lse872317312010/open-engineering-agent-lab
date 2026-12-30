import os
import tempfile
import unittest
from pathlib import Path

from benchmarks.paper_inventory import classic_inventory
from tools.workbench import paper_briz_induction_fig20_evidence as m
from tools.workbench import paper_briz_induction_fig21_evidence as old


def row():
    return next(a for a in classic_inventory()[0] if a["id"] == "5.1")


class BrizFig20Panel(unittest.TestCase):
    def test_wrong_historical(self):
        for bad in (dict(row(), hardware_gate="verified"), {"id": "5.1"}):
            with self.assertRaisesRegex(ValueError, "historical"):
                m.load_briz_induction_fig20_projection("/missing", m.RESULT_SHA, "/missing", bad)

    def test_wrong_result(self):
        with self.assertRaisesRegex(ValueError, "aggregate"):
            m.load_briz_induction_fig20_projection("/missing", "0" * 64, "/missing", row())

    @unittest.skipUnless(
        os.getenv("OEAL_BRIZ_FIG20_RESULT") and os.getenv("OEAL_BRIZ_FIG20_PDF"),
        "exact source and aggregate absent",
    )
    def test_actual(self):
        result = os.environ["OEAL_BRIZ_FIG20_RESULT"]
        pdf = os.environ["OEAL_BRIZ_FIG20_PDF"]
        p = m.load_briz_induction_fig20_projection(result, m.RESULT_SHA, pdf, row())
        h = m.render_local_briz_induction_fig20(p)
        self.assertEqual(h, m.render_local_briz_induction_fig20(p))
        self.assertEqual(h.count("<tr>"), 58)
        for v in (
            "244,800",
            "37,800",
            "48/48",
            "22/48",
            "47/48",
            "1.240541",
            "1.272973",
            "1.054627",
            "1.117376",
            "1.162542",
            "171.936",
            "183.304",
            "不匹配",
            "非连续上界",
            "未完全收敛",
            "不是实测",
            "Fig.21",
            "额定滑差",
        ):
            self.assertIn(v, h)
        for v in (result, pdf, "<img", "<svg", "<script"):
            self.assertNotIn(v, h)
        with tempfile.TemporaryDirectory() as td:
            bad = Path(td) / "bad.pdf"
            bad.write_bytes(b"wrong")
            with self.assertRaises(ValueError):
                m.load_briz_induction_fig20_projection(result, m.RESULT_SHA, bad, row())
            alias = Path(td) / "alias.pdf"
            alias.symlink_to(Path(pdf).resolve())
            with self.assertRaises(ValueError):
                m.load_briz_induction_fig20_projection(result, m.RESULT_SHA, alias, row())
            bad = Path(td) / "bad.json"
            bad.write_bytes(Path(result).read_bytes() + b" ")
            with self.assertRaises(ValueError):
                m.load_briz_induction_fig20_projection(bad, m.RESULT_SHA, pdf, row())
            alias = Path(td) / "alias.json"
            alias.symlink_to(Path(result).resolve())
            with self.assertRaises(ValueError):
                m.load_briz_induction_fig20_projection(alias, m.RESULT_SHA, pdf, row())

    @unittest.skipUnless(
        os.getenv("OEAL_BRIZ_FIG21_RESULT") and os.getenv("OEAL_BRIZ_FIG20_PDF"),
        "exact prior Fig21 aggregate absent",
    )
    def test_prior_preserved(self):
        p = old.load_briz_induction_fig21_projection(
            os.environ["OEAL_BRIZ_FIG21_RESULT"],
            old.RESULT_SHA,
            os.environ["OEAL_BRIZ_FIG20_PDF"],
            row(),
        )
        h = old.render_local_briz_induction_fig21(p)
        self.assertTrue(h)
        self.assertNotIn("Fig.20 静止坐标复矢量频响补充", h)

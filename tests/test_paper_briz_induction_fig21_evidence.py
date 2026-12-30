import os
import tempfile
import unittest
from pathlib import Path

from benchmarks.paper_inventory import classic_inventory
from tools.workbench import paper_briz_induction_fig21_evidence as m
from tools.workbench import paper_briz_l_sensitivity_evidence as old


def row():
    return next(a for a in classic_inventory()[0] if a["id"] == "5.1")


class BrizFig21PanelTest(unittest.TestCase):
    def test_wrong_historical(self):
        for bad in (dict(row(), hardware_gate="verified"), {"id": "5.1"}):
            with self.assertRaisesRegex(ValueError, "historical"):
                m.load_briz_induction_fig21_projection("/missing", m.RESULT_SHA, "/missing", bad)

    def test_wrong_result(self):
        with self.assertRaises(ValueError):
            m.load_briz_induction_fig21_projection("/missing", "0" * 64, "/missing", row())

    @unittest.skipUnless(
        os.getenv("OEAL_BRIZ_FIG21_RESULT") and os.getenv("OEAL_BRIZ_FIG21_PDF"),
        "exact local source and aggregate absent",
    )
    def test_actual(self):
        result = os.environ["OEAL_BRIZ_FIG21_RESULT"]
        pdf = os.environ["OEAL_BRIZ_FIG21_PDF"]
        p = m.load_briz_induction_fig21_projection(result, m.RESULT_SHA, pdf, row())
        h = m.render_local_briz_induction_fig21(p)
        self.assertEqual(h, m.render_local_briz_induction_fig21(p))
        self.assertEqual(h.count("<tr>"), 78)
        self.assertEqual(h.count("null（截断）"), 8)
        for v in (
            "37800",
            "8/8",
            "不匹配",
            "固定转差0/3/6Hz",
            "不是实测样本区间",
            "量纲歧义",
            "1400",
        ):
            self.assertIn(v, h)
        self.assertNotIn(result, h)
        self.assertNotIn(pdf, h)
        self.assertNotIn("<img", h)
        self.assertNotIn("<svg", h)
        with tempfile.TemporaryDirectory() as td:
            bad = Path(td) / "wrong.pdf"
            bad.write_bytes(b"bad")
            with self.assertRaises(ValueError):
                m.load_briz_induction_fig21_projection(result, m.RESULT_SHA, bad, row())
            alias = Path(td) / "alias.pdf"
            alias.symlink_to(Path(pdf).resolve())
            with self.assertRaises(ValueError):
                m.load_briz_induction_fig21_projection(result, m.RESULT_SHA, alias, row())
            mutated = Path(td) / "wrong.json"
            mutated.write_bytes(Path(result).read_bytes() + b" ")
            with self.assertRaises(ValueError):
                m.load_briz_induction_fig21_projection(mutated, m.RESULT_SHA, pdf, row())

    @unittest.skipUnless(
        os.getenv("OEAL_BRIZ_SENSITIVITY_RESULT") and os.getenv("OEAL_BRIZ_FIG21_PDF"),
        "exact earlier L sensitivity result absent",
    )
    def test_prior_preserved(self):
        p = old.load_briz_l_sensitivity_projection(
            os.environ["OEAL_BRIZ_SENSITIVITY_RESULT"],
            old.RESULT_SHA,
            os.environ["OEAL_BRIZ_FIG21_PDF"],
            row(),
        )
        h = old.render_local_briz_l_sensitivity(p)
        self.assertIn("Fig.14/15", h)
        self.assertNotIn("Fig.21 感应电机q轴阶跃补充", h)

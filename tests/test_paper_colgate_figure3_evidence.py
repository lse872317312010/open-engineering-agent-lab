import os
import tempfile
import unittest
from pathlib import Path

from oeal.paper_experiments import catalog
from tools.workbench import paper_colgate_figure3_evidence as m
from tools.workbench import paper_colgate_unilateral_evidence as old


def row():
    return catalog(doi=m.DOI)["entries"][0]


class ColgateFigure3PanelTest(unittest.TestCase):
    def test_wrong_catalog(self):
        bad = row()
        bad["entrypoint"]["argv"] = ["fabricated"]
        with self.assertRaisesRegex(ValueError, "canonical"):
            m.load_colgate_figure3_projection("/missing", m.RESULT_SHA, "/missing", bad)
        bad = row()
        bad["gates"]["hardware"] = "verified"
        with self.assertRaisesRegex(ValueError, "canonical"):
            m.load_colgate_figure3_projection("/missing", m.RESULT_SHA, "/missing", bad)

    def test_wrong_result(self):
        with self.assertRaises(ValueError):
            m.load_colgate_figure3_projection("/missing", "0" * 64, "/missing", row())

    @unittest.skipUnless(
        os.getenv("OEAL_COLGATE_FIG3_RESULT") and os.getenv("OEAL_COLGATE_PDF"),
        "exact source and aggregate absent",
    )
    def test_actual(self):
        result = os.environ["OEAL_COLGATE_FIG3_RESULT"]
        pdf = os.environ["OEAL_COLGATE_PDF"]
        p = m.load_colgate_figure3_projection(result, m.RESULT_SHA, pdf, row())
        html = m.render_local_colgate_figure3(p)
        self.assertEqual(html, m.render_local_colgate_figure3(p))
        self.assertEqual(html.count("<tr>"), 22)
        for v in (
            "5/8",
            "0/8",
            "0.07076923",
            "14.13043",
            "1200",
            "未匹配",
            "碰撞功",
            "候选100/1000Hz",
        ):
            self.assertIn(v, html)
        self.assertNotIn(result, html)
        self.assertNotIn(pdf, html)
        self.assertNotIn("<img", html)
        self.assertNotIn("<svg", html)
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "wrong.pdf"
            p.write_bytes(b"bad")
            with self.assertRaises(ValueError):
                m.load_colgate_figure3_projection(result, m.RESULT_SHA, p, row())
            alias = Path(td) / "alias.pdf"
            alias.symlink_to(Path(pdf).resolve())
            with self.assertRaises(ValueError):
                m.load_colgate_figure3_projection(result, m.RESULT_SHA, alias, row())
            bad = Path(td) / "wrong.json"
            bad.write_bytes(Path(result).read_bytes() + b" ")
            with self.assertRaises(ValueError):
                m.load_colgate_figure3_projection(bad, m.RESULT_SHA, pdf, row())

    @unittest.skipUnless(
        os.getenv("OEAL_COLGATE_UNILATERAL_RESULT"), "exact earlier aggregate absent"
    )
    def test_prior_preserved(self):
        p = old.load_colgate_unilateral_projection(
            os.environ["OEAL_COLGATE_UNILATERAL_RESULT"], old.REVIEWED_RESULT_SHA, row()
        )
        h = old.render_local_colgate_unilateral(p)
        self.assertTrue(h)
        self.assertNotIn("Fig.3 原始位移图形", h)

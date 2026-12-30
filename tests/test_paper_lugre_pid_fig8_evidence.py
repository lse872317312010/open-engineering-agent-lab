import os
import tempfile
import unittest
from pathlib import Path

from benchmarks.paper_inventory import classic_inventory
from tools.workbench import paper_lugre_fig3_lag_evidence as old
from tools.workbench import paper_lugre_pid_fig8_evidence as m


def row():
    return next(a for a in classic_inventory()[0] if a["id"] == "6.1")


class LuGrePidFig8PanelTest(unittest.TestCase):
    def test_wrong_historical(self):
        for bad in (dict(row(), hardware_gate="verified"), {"id": "6.1"}):
            with self.assertRaisesRegex(ValueError, "historical"):
                m.load_lugre_pid_fig8_projection("/missing", m.RESULT_SHA, "/missing", bad)

    def test_wrong_result(self):
        with self.assertRaises(ValueError):
            m.load_lugre_pid_fig8_projection("/missing", "0" * 64, "/missing", row())

    @unittest.skipUnless(
        os.getenv("OEAL_LUGRE_PID_FIG8_RESULT") and os.getenv("OEAL_LUGRE_PDF"),
        "exact local source and aggregate absent",
    )
    def test_actual(self):
        result = os.environ["OEAL_LUGRE_PID_FIG8_RESULT"]
        pdf = os.environ["OEAL_LUGRE_PDF"]
        p = m.load_lugre_pid_fig8_projection(result, m.RESULT_SHA, pdf, row())
        h = m.render_local_lugre_pid_fig8(p)
        self.assertEqual(h, m.render_local_lugre_pid_fig8(p))
        self.assertEqual(h.count("<tr>"), 15)
        for v in (
            "1,768,319",
            "542891",
            "1085646",
            "139782",
            "10/10",
            "0/10",
            "0.6620735",
            "不是实测",
            "真实初值",
            "七个源特征",
            "不匹配",
        ):
            self.assertIn(v, h)
        self.assertNotIn(result, h)
        self.assertNotIn(pdf, h)
        self.assertNotIn("<img", h)
        self.assertNotIn("<svg", h)
        with tempfile.TemporaryDirectory() as td:
            wrong = Path(td) / "wrong.pdf"
            wrong.write_bytes(b"bad")
            with self.assertRaises(ValueError):
                m.load_lugre_pid_fig8_projection(result, m.RESULT_SHA, wrong, row())
            alias = Path(td) / "alias.pdf"
            alias.symlink_to(Path(pdf).resolve())
            with self.assertRaises(ValueError):
                m.load_lugre_pid_fig8_projection(result, m.RESULT_SHA, alias, row())
            bad = Path(td) / "wrong.json"
            bad.write_bytes(Path(result).read_bytes() + b" ")
            with self.assertRaises(ValueError):
                m.load_lugre_pid_fig8_projection(bad, m.RESULT_SHA, pdf, row())

    @unittest.skipUnless(
        os.getenv("OEAL_LUGRE_FIG3_RESULT") and os.getenv("OEAL_LUGRE_PDF"),
        "exact older Fig3 aggregate absent",
    )
    def test_prior_preserved(self):
        p = old.load_lugre_fig3_lag_projection(
            os.environ["OEAL_LUGRE_FIG3_RESULT"],
            old.RESULT_SHA,
            os.environ["OEAL_LUGRE_PDF"],
            row(),
        )
        h = old.render_local_lugre_fig3_lag(p)
        self.assertTrue(h)
        self.assertNotIn("Fig.8 PID极限环仿真补充", h)

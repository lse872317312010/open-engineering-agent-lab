import os
import tempfile
import unittest
from pathlib import Path

from benchmarks.paper_inventory import classic_inventory
from tools.workbench import paper_gao_pid_scaling_fig22_evidence as m


def row():
    return next(a for a in classic_inventory()[0] if a["id"] == "2.3")


class GaoPidScalingPanel(unittest.TestCase):
    def test_wrong_historical(self):
        for bad in (
            dict(row(), hardware_gate="verified"),
            {"id": "2.3"},
            next(a for a in classic_inventory()[0] if a["id"] == "6.2"),
        ):
            with self.assertRaisesRegex(ValueError, "historical"):
                m.load_gao_pid_scaling_fig22_projection("/missing", m.RESULT_SHA, "/missing", bad)

    def test_wrong_result(self):
        with self.assertRaisesRegex(ValueError, "aggregate"):
            m.load_gao_pid_scaling_fig22_projection("/missing", "0" * 64, "/missing", row())

    @unittest.skipUnless(
        os.getenv("OEAL_GAO_PID_SCALING_RESULT") and os.getenv("OEAL_GAO_BANDWIDTH_PDF"),
        "exact source and aggregate absent",
    )
    def test_actual(self):
        result = os.environ["OEAL_GAO_PID_SCALING_RESULT"]
        pdf = os.environ["OEAL_GAO_BANDWIDTH_PDF"]
        p = m.load_gao_pid_scaling_fig22_projection(result, m.RESULT_SHA, pdf, row())
        h = m.render_local_gao_pid_scaling_fig22(p)
        self.assertEqual(h, m.render_local_gao_pid_scaling_fig22(p))
        self.assertEqual(h.count("<tr>"), 43)
        for v in (
            "2.3934720865",
            "23.9347208651",
            "82.3717926684",
            "75,134",
            "17/17",
            "12/14",
            "3/17",
            "5/14",
            "0/14",
            "0.8006",
            "0.1570",
            "20/56",
            "经典6.2",
            "不是实测硬件",
            "增益交越不是闭环",
            "无独立解析，仅双网格",
        ):
            self.assertIn(v, h)
        for v in (result, pdf, "<img", "<svg", "<script"):
            self.assertNotIn(v, h)
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "bad.pdf"
            p.write_bytes(b"wrong")
            with self.assertRaises(ValueError):
                m.load_gao_pid_scaling_fig22_projection(result, m.RESULT_SHA, p, row())
            alias = Path(td) / "alias.pdf"
            alias.symlink_to(Path(pdf).resolve())
            with self.assertRaises(ValueError):
                m.load_gao_pid_scaling_fig22_projection(result, m.RESULT_SHA, alias, row())
            bad = Path(td) / "bad.json"
            bad.write_bytes(Path(result).read_bytes() + b" ")
            with self.assertRaises(ValueError):
                m.load_gao_pid_scaling_fig22_projection(bad, m.RESULT_SHA, pdf, row())
            alias = Path(td) / "alias.json"
            alias.symlink_to(Path(result).resolve())
            with self.assertRaises(ValueError):
                m.load_gao_pid_scaling_fig22_projection(alias, m.RESULT_SHA, pdf, row())

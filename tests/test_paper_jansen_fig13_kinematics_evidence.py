import copy
import os
import tempfile
import unittest
from pathlib import Path

from benchmarks.paper_inventory import classic_inventory
from oeal.paper_experiments import catalog
from tools.workbench import paper_jansen_fig8_loading_evidence as loading
from tools.workbench import paper_jansen_fig13_kinematics_evidence as m
from tools.workbench import paper_jansen_pwm_clock_evidence as pwm


def row():
    return catalog(doi=m.DOI)["entries"][0]


class JansenFig13Panel(unittest.TestCase):
    def test_wrong_row(self):
        bad = copy.deepcopy(row())
        bad["gates"]["hardware"] = "verified"
        for alt in (bad, dict(row(), label="invented"), {"id": "5.5"}):
            with self.assertRaisesRegex(ValueError, "identity"):
                m.load_jansen_fig13_kinematics_projection("/missing", m.RESULT_SHA, "/missing", alt)

    def test_wrong_result(self):
        with self.assertRaisesRegex(ValueError, "aggregate"):
            m.load_jansen_fig13_kinematics_projection("/missing", "0" * 64, "/missing", row())

    @unittest.skipUnless(
        os.getenv("OEAL_JANSEN_FIG13_RESULT") and os.getenv("OEAL_JANSEN_FIG13_PDF"),
        "exact source and aggregate absent",
    )
    def test_actual(self):
        result = os.environ["OEAL_JANSEN_FIG13_RESULT"]
        pdf = os.environ["OEAL_JANSEN_FIG13_PDF"]
        p = m.load_jansen_fig13_kinematics_projection(result, m.RESULT_SHA, pdf, row())
        h = m.render_local_jansen_fig13_kinematics(p)
        self.assertEqual(h, m.render_local_jansen_fig13_kinematics(p))
        self.assertEqual(h.count("<tr>"), 23)
        for v in (
            "1.8872",
            "1.9295",
            "-771.4715",
            "-1628.3858",
            "-390.1148",
            "1/8",
            "0/8",
            "2/8",
            "5/8",
            "6/8",
            "7/8",
            "8/8",
            "1.3089–1.4640s",
            "-0.2533",
            "-2.8771",
            "1,731",
            "33%磁通",
            "10%转矩",
            "不能辨识真实归一化",
            "不是本次实际硬件试验",
            "Fig.8",
            "Fig.10",
            "Fig.12",
        ):
            self.assertIn(v, h)
        for v in (result, pdf, "<img", "<svg", "<script"):
            self.assertNotIn(v, h)
        with tempfile.TemporaryDirectory() as td:
            bad = Path(td) / "bad.pdf"
            bad.write_bytes(b"wrong")
            with self.assertRaises(ValueError):
                m.load_jansen_fig13_kinematics_projection(result, m.RESULT_SHA, bad, row())
            linked = Path(td) / "alias.pdf"
            linked.symlink_to(Path(pdf).resolve())
            with self.assertRaises(ValueError):
                m.load_jansen_fig13_kinematics_projection(result, m.RESULT_SHA, linked, row())
            bad = Path(td) / "bad.json"
            bad.write_bytes(Path(result).read_bytes() + b" ")
            with self.assertRaises(ValueError):
                m.load_jansen_fig13_kinematics_projection(bad, m.RESULT_SHA, pdf, row())
            linked = Path(td) / "alias.json"
            linked.symlink_to(Path(result).resolve())
            with self.assertRaises(ValueError):
                m.load_jansen_fig13_kinematics_projection(linked, m.RESULT_SHA, pdf, row())

    @unittest.skipUnless(
        os.getenv("OEAL_JANSEN_FIG8_RESULT")
        and os.getenv("OEAL_JANSEN_PWM_RESULT")
        and os.getenv("OEAL_JANSEN_FIG13_PDF"),
        "exact prior aggregates absent",
    )
    def test_prior_preserved(self):
        pdf = os.environ["OEAL_JANSEN_FIG13_PDF"]
        hist = next(a for a in classic_inventory()[0] if a["id"] == "5.5")
        a = loading.render_local_jansen_fig8_loading(
            loading.load_jansen_fig8_loading_projection(
                os.environ["OEAL_JANSEN_FIG8_RESULT"], loading.RESULT_SHA, pdf, hist
            )
        )
        b = pwm.render_local_jansen_pwm_clock(
            pwm.load_jansen_pwm_clock_projection(
                os.environ["OEAL_JANSEN_PWM_RESULT"], pwm.RESULT_SHA, pdf, row()
            )
        )
        self.assertTrue(a)
        self.assertTrue(b)
        for h in (a, b):
            self.assertNotIn("Fig.13 角度/速度图形运动学一致性补充", h)

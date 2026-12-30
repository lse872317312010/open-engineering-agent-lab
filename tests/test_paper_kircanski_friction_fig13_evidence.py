import copy
import os
import tempfile
import unittest
from pathlib import Path

from oeal.paper_experiments import catalog
from tools.workbench import paper_kircanski_contact_ramps_evidence as contact
from tools.workbench import paper_kircanski_friction_fig13_evidence as m
from tools.workbench import paper_kircanski_stiffness_display_evidence as stiffness


def row():
    return catalog(doi=m.DOI)["entries"][0]


class KircanskiFig13Panel(unittest.TestCase):
    def test_wrong_row(self):
        bad = copy.deepcopy(row())
        bad["gates"]["hardware"] = "verified"
        for alt in (bad, dict(row(), label="invented"), {"id": "7.4"}):
            with self.assertRaisesRegex(ValueError, "identity"):
                m.load_kircanski_friction_fig13_projection(
                    "/missing", m.RESULT_SHA, "/missing", alt
                )

    def test_wrong_result(self):
        with self.assertRaisesRegex(ValueError, "aggregate"):
            m.load_kircanski_friction_fig13_projection("/missing", "0" * 64, "/missing", row())

    @unittest.skipUnless(
        os.getenv("OEAL_KIRCANSKI_FIG13_RESULT") and os.getenv("OEAL_KIRCANSKI_FIG13_PDF"),
        "exact source and result absent",
    )
    def test_actual(self):
        result = os.environ["OEAL_KIRCANSKI_FIG13_RESULT"]
        pdf = os.environ["OEAL_KIRCANSKI_FIG13_PDF"]
        p = m.load_kircanski_friction_fig13_projection(result, m.RESULT_SHA, pdf, row())
        h = m.render_local_kircanski_friction_fig13(p)
        self.assertEqual(h, m.render_local_kircanski_friction_fig13(p))
        self.assertEqual(h.count("<tr>"), 41)
        for v in (
            "29/32",
            "25/32",
            "21/32",
            "1/32",
            "0/32",
            "7,200",
            "0.006283185",
            "0.006338600",
            "0.316930013",
            "50倍高估",
            "非原文方向",
            "不是独立留出",
            "Rotor angle",
            "不是复原的同步时序",
            "固定输出端实际功为0",
            "Fig.6–9",
            "Fig.11/12",
        ):
            self.assertIn(v, h)
        for v in (result, pdf, "<img", "<svg", "<script"):
            self.assertNotIn(v, h)
        with tempfile.TemporaryDirectory() as td:
            bad = Path(td) / "bad.pdf"
            bad.write_bytes(b"wrong")
            with self.assertRaises(ValueError):
                m.load_kircanski_friction_fig13_projection(result, m.RESULT_SHA, bad, row())
            linked = Path(td) / "alias.pdf"
            linked.symlink_to(Path(pdf).resolve())
            with self.assertRaises(ValueError):
                m.load_kircanski_friction_fig13_projection(result, m.RESULT_SHA, linked, row())
            bad = Path(td) / "bad.json"
            bad.write_bytes(Path(result).read_bytes() + b" ")
            with self.assertRaises(ValueError):
                m.load_kircanski_friction_fig13_projection(bad, m.RESULT_SHA, pdf, row())
            linked = Path(td) / "alias.json"
            linked.symlink_to(Path(result).resolve())
            with self.assertRaises(ValueError):
                m.load_kircanski_friction_fig13_projection(linked, m.RESULT_SHA, pdf, row())

    @unittest.skipUnless(
        os.getenv("OEAL_KIRCANSKI_CONTACT_RESULT")
        and os.getenv("OEAL_KIRCANSKI_STIFFNESS_RESULT")
        and os.getenv("OEAL_KIRCANSKI_FIG13_PDF"),
        "exact prior aggregates absent",
    )
    def test_prior_preserved(self):
        pdf = os.environ["OEAL_KIRCANSKI_FIG13_PDF"]
        a = contact.render_local_kircanski_contact_ramps(
            contact.load_kircanski_contact_ramps_projection(
                os.environ["OEAL_KIRCANSKI_CONTACT_RESULT"], contact.RESULT_SHA, pdf, row()
            )
        )
        b = stiffness.render_local_kircanski_stiffness_display(
            stiffness.load_kircanski_stiffness_display_projection(
                os.environ["OEAL_KIRCANSKI_STIFFNESS_RESULT"], stiffness.RESULT_SHA, pdf, row()
            )
        )
        self.assertTrue(a)
        self.assertTrue(b)
        for h in (a, b):
            self.assertNotIn("Fig.13 摩擦残差坐标及功补充", h)

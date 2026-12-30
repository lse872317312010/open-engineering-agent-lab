import os
import tempfile
import unittest
from pathlib import Path

from oeal.paper_experiments import catalog
from tools.workbench import paper_zhu_slot_factor_evidence as m


def row():
    return catalog(doi=m.DOI)["entries"][0]


class ZhuSlotFactorPanelTest(unittest.TestCase):
    def test_wrong_catalog(self):
        with self.assertRaises(ValueError):
            m.load_zhu_slot_factor_projection(
                "/missing",
                m.RESULT_SHA,
                "/missing",
                dict(row(), cohort_ref={"id": "4.3", "group": "classic"}),
            )
        bad = row()
        bad["entrypoint"]["sha256"] = "0" * 64
        with self.assertRaises(ValueError):
            m.load_zhu_slot_factor_projection("/missing", m.RESULT_SHA, "/missing", bad)

    def test_fabricated_and_mutated_catalog(self):
        bad = row()
        bad["entrypoint"]["argv"] = ["fake"]
        with self.assertRaisesRegex(ValueError, "canonical"):
            m.load_zhu_slot_factor_projection("/missing", m.RESULT_SHA, "/missing", bad)
        bad = row()
        bad["gates"]["hardware"] = "verified"
        with self.assertRaisesRegex(ValueError, "canonical"):
            m.load_zhu_slot_factor_projection("/missing", m.RESULT_SHA, "/missing", bad)
        bad = {
            k: row()[k]
            for k in ("doi", "intake_cohort", "input_policy", "cohort_ref", "entrypoint")
        }
        with self.assertRaisesRegex(ValueError, "canonical"):
            m.load_zhu_slot_factor_projection("/missing", m.RESULT_SHA, "/missing", bad)

    def test_wrong_result(self):
        with self.assertRaises(ValueError):
            m.load_zhu_slot_factor_projection("/missing", "0" * 64, "/missing", row())

    @unittest.skipUnless(
        os.getenv("OEAL_ZHU_SLOT_RESULT") and os.getenv("OEAL_ZHU_SLOT_PDF"),
        "exact operator-local PDF and result absent",
    )
    def test_actual(self):
        result = os.environ["OEAL_ZHU_SLOT_RESULT"]
        pdf = os.environ["OEAL_ZHU_SLOT_PDF"]
        p = m.load_zhu_slot_factor_projection(result, m.RESULT_SHA, pdf, row())
        html = m.render_local_zhu_slot_factor(p)
        self.assertEqual(html, m.render_local_zhu_slot_factor(p))
        self.assertEqual(html.count("<tr>"), 23)
        for v in ("7/7", "12/12", "3/7", "1/12", "2100", "25", "0.610169", "0.600000", "未匹配"):
            self.assertIn(v, html)
        self.assertNotIn(pdf, html)
        self.assertNotIn(result, html)
        self.assertNotIn("<img", html)
        with tempfile.TemporaryDirectory() as td:
            wrong = Path(td) / "wrong.pdf"
            wrong.write_bytes(b"bad")
            with self.assertRaises(ValueError):
                m.load_zhu_slot_factor_projection(result, m.RESULT_SHA, wrong, row())
            bad = Path(td) / "wrong.json"
            bad.write_bytes(Path(result).read_bytes() + b" ")
            with self.assertRaises(ValueError):
                m.load_zhu_slot_factor_projection(bad, m.RESULT_SHA, pdf, row())
            alias = Path(td) / "alias.pdf"
            alias.symlink_to(Path(pdf).resolve())
            with self.assertRaises(ValueError):
                m.load_zhu_slot_factor_projection(result, m.RESULT_SHA, alias, row())

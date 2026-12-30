"""All six exact local confirmations must actually appear in historical rendering."""
import os
import unittest

from oeal.paper_experiments import catalog
from tools.workbench import paper_briz_confirmation_evidence as briz
from tools.workbench import paper_briz_l_sensitivity_evidence as briz_sensitivity
from tools.workbench import paper_han_eso_confirmation_evidence as han
from tools.workbench import paper_han_full_adrc_evidence as han_full
from tools.workbench import paper_he_ffrls_confirmation_evidence as he
from tools.workbench import paper_lugre_confirmation_evidence as lugre
from tools.workbench import paper_wang_rst_confirmation_evidence as wang
from tools.workbench import paper_zwerger_confirmation_evidence as zwerger
from tools.workbench.paper_experiments import render_catalog

FIXTURES = {
    "he_confirmation": ("OEAL_CONFIRMATION_HE", he.LEDGER),
    "wang_rst_confirmation": ("OEAL_CONFIRMATION_WANG_RST", wang.LEDGER),
    "zwerger_confirmation": ("OEAL_CONFIRMATION_ZWERGER", zwerger.LEDGER),
    "lugre_confirmation": ("OEAL_CONFIRMATION_LUGRE", lugre.LEDGER),
    "briz_confirmation": ("OEAL_CONFIRMATION_BRIZ", briz.LEDGER),
    "han_confirmation": ("OEAL_CONFIRMATION_HAN", han.LEDGER),
}
HEADINGS = (
    "FFRLS 四行递推确认（本地）",
    "2DOF RST 标称递推确认（本地）",
    "正文 d 轴 EKF 条件递推确认（本地）",
    "LuGre 恒速保持递推确认（本地）",
    "Briz 复矢量 PI 递推确认（本地）",
    "Han 线性离散 ESO 递推确认（本地）",
    "操作者本地证据 · Han 2009 Eq.26 完整非线性 ADRC · 经典2.4",
    "操作者本地证据 · Briz 2000 经典5.1 · Fig.14/15 电感估计敏感度补充",
)
ADDITIONAL = ("OEAL_HAN_FULL_EVIDENCE_RESULT", "OEAL_HAN_PDF",
              "OEAL_BRIZ_SENSITIVITY_RESULT", "OEAL_BRIZ_PDF")


class ConfirmationRenderTest(unittest.TestCase):
    def test_default_does_not_emit_confirmation_headings(self):
        page = render_catalog(catalog(), include_historical=True)
        for heading in HEADINGS:
            self.assertNotIn(heading, page)

    @unittest.skipUnless(
        all(os.getenv(name) for name, _ in FIXTURES.values())
        and all(os.getenv(name) for name in ADDITIONAL),
        "exact independent local confirmation and supplement receipts needed",
    )
    def test_all_six_and_historical_supplements_are_visible_once(self):
        options = {key: (os.environ[name], sha) for key, (name, sha) in FIXTURES.items()}
        options["han_evidence"] = (
            os.environ[ADDITIONAL[0]], han_full.REVIEWED_RESULT_SHA, os.environ[ADDITIONAL[1]],
        )
        options["briz_sensitivity_evidence"] = (
            os.environ[ADDITIONAL[2]], briz_sensitivity.RESULT_SHA, os.environ[ADDITIONAL[3]],
        )
        page = render_catalog(catalog(), include_historical=True, **options)
        for heading in HEADINGS:
            self.assertEqual(page.count(heading), 1, heading)
        self.assertNotIn("/workspace/", page)
        self.assertNotIn("<script", page)
        self.assertEqual(page, render_catalog(catalog(), include_historical=True, **options))

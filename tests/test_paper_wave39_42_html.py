"""New source-derived evidence integrates without replacing historical gates."""

import os
import unittest
from pathlib import Path

from oeal.paper_experiments import catalog
from tools.workbench.paper_experiments import render_catalog

EXPECTED = {
    "liu": "8a859a8f807dbde6300e55a82975446364ef9ec3d7ac0ccc5d8137cfa2a60b86",
    "laksar": "1e8286952791b8c1ae97fceb7293f6ee6f70f27e819191950f67ca7e9fdb288d",
    "deluca": "4dee78f863b6d67216d0b687cc0752b0a6b23525217c11b3b15e29eae4db0ad3",
    "jansen": "58589c102dc489e14d0746081dbfff96b01413f4707463715ac304bc238fa8f1",
    "lisinski": "7465a2de3afe14a3e315bf71d596812aec40a3ddbbe07718845e13679b789984",
    "kircanski": "dbade06dfc096b374eb91424d40c2e118add848adb881136ee1f817f6dab26cd",
    "yuhao": "ea42e97c8462d7ac291d162bcb5ac1c15525606e041e6dfccc8c7c248b7fcb14",
    "wang": "e1e9c06ef3ec9af940a292f2aa0b9c8d3854ff76e28924acd89c59f8eeb9dbad",
    "yuan": "768c639b8b208194de00def5bac19a6752c35a03942a2f7267fd06b6c6051ad3",
    "wohlleben": "7651d8b56587797d7fd672691d7f51043b187c0ad69121bd73daff505928f7e2",
}
REQUIRED = (
    "OEAL_LIU_SERIES_RESULT",
    "OEAL_LIU_PDF",
    "OEAL_LAKSAR_EVIDENCE_RESULT",
    "OEAL_LAKSAR_EVIDENCE_SOURCE",
    "OEAL_DELUCA_PASSIVITY_RESULT",
    "OEAL_DELUCA_PDF",
    "OEAL_JANSEN_PWM_RESULT",
    "OEAL_JANSEN_PDF",
    "OEAL_LISINSKI_RESULT",
    "OEAL_LISINSKI_PDF",
    "OEAL_KIRCANSKI_CURRENT_RESULT",
    "OEAL_KIRCANSKI_PDF",
    "OEAL_YU_HAO_RV_RESULT",
    "OEAL_WANG_JOINT_EVIDENCE_ROOT",
    "OEAL_YUAN_SOURCE_RAMP_EVIDENCE_ROOT",
    "OEAL_WOHLLEBEN_ROOT",
    "OEAL_WOHLLEBEN_RESULT",
)


class Wave39SourceHTMLTests(unittest.TestCase):
    def test_wrong_identity_fails_before_output(self):
        doc = catalog()
        for opts in (
            {"liu_series_evidence": ("missing", "0" * 64, "missing")},
            {"laksar_evidence": ("missing", "0" * 64, "missing")},
            {"deluca_passivity_evidence": ("missing", "0" * 64, "missing")},
            {"jansen_pwm_evidence": ("missing", "0" * 64, "missing")},
            {"lisinski_evidence": ("missing", "0" * 64, "missing")},
            {"kircanski_current_evidence": ("missing", "0" * 64, "missing")},
            {"yu_hao_rv_evidence": ("missing", "0" * 64)},
            {"wang_joint_source_evidence": "missing"},
            {"yuan_ramp_evidence": "missing"},
            {"wohlleben_evidence": ("missing", "0" * 64, "missing")},
        ):
            with self.subTest(opts=opts), self.assertRaises((ValueError, OSError)):
                render_catalog(doc, **opts)

    @unittest.skipUnless(all(os.getenv(k) for k in REQUIRED), "reviewed local inputs absent")
    def test_actual_source_append_and_historical_identity(self):
        e = os.environ

        def triplet(result, identity, source):
            return e[result], EXPECTED[identity], e[source]

        opts = dict(
            liu_series_evidence=triplet("OEAL_LIU_SERIES_RESULT", "liu", "OEAL_LIU_PDF"),
            laksar_evidence=triplet(
                "OEAL_LAKSAR_EVIDENCE_RESULT", "laksar", "OEAL_LAKSAR_EVIDENCE_SOURCE"
            ),
            deluca_passivity_evidence=triplet(
                "OEAL_DELUCA_PASSIVITY_RESULT", "deluca", "OEAL_DELUCA_PDF"
            ),
            jansen_pwm_evidence=triplet("OEAL_JANSEN_PWM_RESULT", "jansen", "OEAL_JANSEN_PDF"),
            lisinski_evidence=triplet("OEAL_LISINSKI_RESULT", "lisinski", "OEAL_LISINSKI_PDF"),
            kircanski_current_evidence=triplet(
                "OEAL_KIRCANSKI_CURRENT_RESULT", "kircanski", "OEAL_KIRCANSKI_PDF"
            ),
            yu_hao_rv_evidence=(e["OEAL_YU_HAO_RV_RESULT"], EXPECTED["yuhao"]),
            wang_joint_source_evidence=e["OEAL_WANG_JOINT_EVIDENCE_ROOT"],
            yuan_ramp_evidence=e["OEAL_YUAN_SOURCE_RAMP_EVIDENCE_ROOT"],
            wohlleben_evidence=triplet("OEAL_WOHLLEBEN_RESULT", "wohlleben", "OEAL_WOHLLEBEN_ROOT"),
        )
        doc = catalog()
        page = render_catalog(doc, include_historical=True, **opts)
        self.assertEqual(page, render_catalog(doc, include_historical=True, **opts))
        for digest in EXPECTED.values():
            self.assertIn(digest, page)
        self.assertIn('data-paper-id="8.5"', page)
        for key in REQUIRED:
            self.assertNotIn(str(Path(e[key]).resolve()), page)
        self.assertNotIn("<script", page)
        base = render_catalog(doc, include_historical=True)
        for digest in EXPECTED.values():
            self.assertNotIn(digest, base)

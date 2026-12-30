"""Historical source supplements remain distinct and source paths private."""

import os
import unittest

from oeal.paper_experiments import catalog
from tools.workbench.paper_experiments import render_catalog

DIGESTS = {
    "katz": "59ac66ee9e0882cc8e2549f48a9eeab9a5a19303eac56d56d562830306420819",
    "hu": "e1ad2ee470a762e39c8f8e5b796b263eb77b59d0f5a21ba64a61a058f94485a0",
    "zhu_arc": "323496dbe01af70c8fe0f10fc765c4ad5e776b05ece0915437821fff54ff3b23",
    "zhu_measured": "a6f0c70bf145dbfdeb35d39c342cc47a7de12975dd9e0f997686fd382c4a9e64",
    "sorrentino": "97f98f8c6cf54fbe23b4eee3c00cc0e26c9a254b716a520c035764d0e4a1df5d",
    "zwerger": "2b0a2bb1e0ac957d923db436523290ad07561bbe5c2fbb89fdb16a7113e19025",
}
REQUIRED = (
    "OEAL_KATZ_CROSS_BLOCK_RESULT",
    "OEAL_KATZ_AUTHOR_REPO",
    "OEAL_KATZ_THERMAL_RESULT",
    "OEAL_HU_FIG13_EVIDENCE_ROOT",
    "OEAL_ZHU_ARC_RESULT",
    "OEAL_ZHU_MEASURED_RESULT",
    "OEAL_ZHU_PDF",
    "OEAL_SORRENTINO_RESULT",
    "OEAL_SORRENTINO_ROOT",
    "OEAL_ZWERGER_HIL_EVIDENCE_ROOT",
)


class Wave43Panels(unittest.TestCase):
    def test_guards(self):
        doc = catalog()
        for kw in (
            {"katz_cross_evidence": ("missing", "0" * 64, "missing")},
            {"hu_fig13_evidence": "missing"},
            {"zhu_pole_arc_evidence": ("missing", "0" * 64, "missing")},
            {"zhu_measured_evidence": ("missing", "0" * 64, "missing")},
            {"sorrentino_evidence": ("missing", "0" * 64, "missing")},
            {"zwerger_hil_evidence": "missing"},
        ):
            with self.subTest(kw=kw), self.assertRaises((ValueError, OSError)):
                render_catalog(doc, **kw)

    @unittest.skipUnless(all(os.getenv(k) for k in REQUIRED), "reviewed source fixtures absent")
    def test_actual_local_history(self):
        e = os.environ
        old_katz_sha = "7c37d3c282c920f6d05cec437ddcdd859d4c8b7b87582b58cb34f394bc26ab83"
        opts = dict(
            katz_cross_evidence=(
                e["OEAL_KATZ_CROSS_BLOCK_RESULT"],
                DIGESTS["katz"],
                e["OEAL_KATZ_AUTHOR_REPO"],
            ),
            katz_thermal_evidence=(
                e["OEAL_KATZ_THERMAL_RESULT"],
                old_katz_sha,
                e["OEAL_KATZ_AUTHOR_REPO"],
            ),
            hu_fig13_evidence=e["OEAL_HU_FIG13_EVIDENCE_ROOT"],
            zhu_pole_arc_evidence=(e["OEAL_ZHU_ARC_RESULT"], DIGESTS["zhu_arc"], e["OEAL_ZHU_PDF"]),
            zhu_measured_evidence=(
                e["OEAL_ZHU_MEASURED_RESULT"],
                DIGESTS["zhu_measured"],
                e["OEAL_ZHU_PDF"],
            ),
            sorrentino_evidence=(
                e["OEAL_SORRENTINO_RESULT"],
                DIGESTS["sorrentino"],
                e["OEAL_SORRENTINO_ROOT"],
            ),
        )
        opts["zwerger_hil_evidence"] = e["OEAL_ZWERGER_HIL_EVIDENCE_ROOT"]
        doc = catalog()
        page = render_catalog(doc, include_historical=True, **opts)
        self.assertEqual(page, render_catalog(doc, include_historical=True, **opts))
        for digest in (*DIGESTS.values(), old_katz_sha):
            self.assertIn(digest, page)
        self.assertIn('data-paper-id="8.3"', page)
        self.assertIn('data-paper-id="4.4"', page)
        self.assertNotIn("<script", page)
        for key in REQUIRED:
            self.assertNotIn(e[key], page)

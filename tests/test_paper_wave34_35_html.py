"""Integrated optional panels preserve canonical rows and prior Gier evidence."""

import os
import unittest
from pathlib import Path

from oeal.paper_experiments import catalog
from tools.workbench.paper_bam_erob_evidence import REVIEWED_RESULT_SHA as BAM_SHA
from tools.workbench.paper_bassani_avc_evidence import REVIEWED_RESULT_SHA as BASSANI_SHA
from tools.workbench.paper_colgate_unilateral_evidence import REVIEWED_RESULT_SHA as COLGATE_SHA
from tools.workbench.paper_experiments import render_catalog
from tools.workbench.paper_gier_fig16_evidence import RECEIPT_SHA as GIER_SHA


class IntegratedWave34Panels(unittest.TestCase):
    def test_incorrect_digest_fails_before_any_result_read(self):
        with self.assertRaises(ValueError):
            render_catalog(catalog(), colgate_unilateral_evidence=("missing", "0" * 64))
        with self.assertRaises(ValueError):
            render_catalog(catalog(), bassani_avc_evidence=("missing", "0" * 64))
        with self.assertRaises(ValueError):
            render_catalog(catalog(), bam_erob_evidence=("missing", "0" * 64, "missing"))

    @unittest.skipUnless(
        all(
            os.getenv(key)
            for key in (
                "OEAL_WAVE34_COLGATE_RESULT",
                "OEAL_WAVE34_BASSANI_RESULT",
                "OEAL_GIER_FIG16_EVIDENCE_ROOT",
                "OEAL_BAM_EROB_EVIDENCE_RESULT",
                "OEAL_BAM_EROB_EVIDENCE_SOURCE",
                "OEAL_GIER_EQ13_ARCHIVE",
            )
        ),
        "actual authorized local derived sources required",
    )
    def test_optional_panels_and_existing_gier_adjunct(self):
        def resolve(name):
            return Path(os.environ[name]).resolve()

        kwargs = dict(
            colgate_unilateral_evidence=(resolve("OEAL_WAVE34_COLGATE_RESULT"), COLGATE_SHA),
            bassani_avc_evidence=(resolve("OEAL_WAVE34_BASSANI_RESULT"), BASSANI_SHA),
            gier_fig16_evidence=resolve("OEAL_GIER_FIG16_EVIDENCE_ROOT"),
            bam_erob_evidence=(
                resolve("OEAL_BAM_EROB_EVIDENCE_RESULT"),
                BAM_SHA,
                resolve("OEAL_BAM_EROB_EVIDENCE_SOURCE"),
            ),
            gier_evidence=resolve("OEAL_GIER_EQ13_ARCHIVE"),
        )
        document = catalog()
        page = render_catalog(document, **kwargs)
        self.assertEqual(page, render_catalog(document, **kwargs))
        for marker in (COLGATE_SHA, BASSANI_SHA, BAM_SHA, GIER_SHA, "306,795", "25,068"):
            self.assertIn(marker, page)
        self.assertNotIn(str(resolve("OEAL_BAM_EROB_EVIDENCE_SOURCE")), page)
        self.assertNotIn("<script", page)
        old = render_catalog(document, gier_evidence=kwargs["gier_evidence"])
        self.assertGreater(page.count("<svg"), old.count("<svg"))
        self.assertNotIn(GIER_SHA, render_catalog(document))

    def test_additional_profiles_and_historical_guards(self):
        document = catalog()
        for option in (
            {"gao_paired_evidence": ("missing", "0" * 64, "missing")},
            {"hinkkanen_design4_evidence": ("missing", "0" * 64)},
            {"zhang_confirmation": ("missing", "0" * 64)},
            {"lc_confirmation": ("missing", "0" * 64)},
            {"zezula_confirmation": ("missing", "0" * 64)},
            {"katz_thermal_evidence": ("missing", "0" * 64, "missing")},
            {"tnn_reciprocity_evidence": "missing"},
        ):
            with self.subTest(option=option), self.assertRaises((ValueError, OSError)):
                render_catalog(document, **option)

    @unittest.skipUnless(
        all(
            os.getenv(key)
            for key in (
                "OEAL_GAO_PAIRED_EVIDENCE_RESULT",
                "OEAL_HINKKANEN_PANEL_D4_ROOT",
                "OEAL_HINKKANEN_PANEL_D2_ROOT",
                "OEAL_CONFIRMATION_ZHANG",
                "OEAL_CONFIRMATION_LC",
                "OEAL_CONFIRMATION_ZEZULA",
                "OEAL_KATZ_THERMAL_RESULT",
                "OEAL_TNN_RECIPROCITY_EVIDENCE_ROOT",
            )
        ),
        "actual authorized local summaries required",
    )
    def test_combined_profiles_and_classic_no_doi(self):
        from tools.workbench.paper_confirmation_evidence import PROFILES
        from tools.workbench.paper_gao_paired_evidence import REVIEWED_RESULT_SHA as gao_sha
        from tools.workbench.paper_katz_measured_thermal_evidence import RESULT_SHA as katz_sha
        from tools.workbench.paper_tnn_reciprocity_evidence import RESULT_SHA as tnn_sha

        e = os.environ
        options = dict(
            gao_paired_evidence=(e["OEAL_GAO_PAIRED_EVIDENCE_RESULT"], gao_sha, e["OEAL_GAO_PDF"]),
            hinkkanen_design4_evidence=(
                e["OEAL_HINKKANEN_PANEL_D4_ROOT"],
                e["OEAL_HINKKANEN_PANEL_D4_SHA256"],
            ),
            hinkkanen_design2_evidence=(
                e["OEAL_HINKKANEN_PANEL_D2_ROOT"],
                e["OEAL_HINKKANEN_PANEL_D2_SHA256"],
            ),
            zhang_confirmation=(e["OEAL_CONFIRMATION_ZHANG"], PROFILES["zhang"]["ledger"]),
            lc_confirmation=(e["OEAL_CONFIRMATION_LC"], PROFILES["lc"]["ledger"]),
            zezula_confirmation=(e["OEAL_CONFIRMATION_ZEZULA"], PROFILES["zezula"]["ledger"]),
            katz_thermal_evidence=(
                e["OEAL_KATZ_THERMAL_RESULT"],
                katz_sha,
                e["OEAL_KATZ_AUTHOR_REPO"],
            ),
            tnn_reciprocity_evidence=e["OEAL_TNN_RECIPROCITY_EVIDENCE_ROOT"],
        )
        document = catalog()
        page = render_catalog(document, include_historical=True, **options)
        self.assertEqual(page, render_catalog(document, include_historical=True, **options))
        for identity in (gao_sha, katz_sha, tnn_sha, *(p["ledger"] for p in PROFILES.values())):
            self.assertIn(identity, page)
        self.assertIn('data-paper-id="8.3"', page)
        self.assertNotIn("<script", page)
        self.assertNotIn(e["OEAL_KATZ_AUTHOR_REPO"], page)
        self.assertNotIn(katz_sha, render_catalog(document, include_historical=True))

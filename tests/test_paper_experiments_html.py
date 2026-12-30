"""HTML projection regression: canonical catalog gates and offline boundaries."""

import copy
import json
import os
import re
import tempfile
import unittest
from collections import Counter
from html.parser import HTMLParser
from pathlib import Path
from unittest.mock import patch

from oeal.paper_experiments import catalog
from oeal.paper_queue import build_queue, load_batches
from tools.workbench.paper_experiments import (
    _paper_anchor,
    frontier_fixture_paths,
    main,
    render_catalog,
)

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = [
    ROOT / "examples" / "paper" / (name + "-discovery.json")
    for name in ("hu", "motor-control", "drive-control", "drive-observers")
] + frontier_fixture_paths(ROOT)
FRONTIER_COUNT = len(build_queue(load_batches(frontier_fixture_paths(ROOT)))["candidates"])
FIXED_CATALOG_COUNT = 20
CLASSIC_CATALOG_COUNT = 16
HISTORICAL_SUPPLEMENT_COUNT = FIXED_CATALOG_COUNT + CLASSIC_CATALOG_COUNT
CATALOG_COUNT = FRONTIER_COUNT + HISTORICAL_SUPPLEMENT_COUNT
PORTFOLIO_COUNT = FRONTIER_COUNT + 60


class PageParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.articles = []
        self.ids = set()
        self.hrefs = []
        self.tags = []
        self.text = []
        self.bad_attrs = []
        self.duplicate_ids = []
        self.current_article = None
        self.article_text = {}
        self.supplements = 0

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        self.tags.append(tag)
        if tag == "article":
            self.articles.append(attrs)
            self.current_article = attrs["id"]
            self.article_text[self.current_article] = []
        if attrs.get("data-supplement") == "catalog-pointer":
            self.supplements += 1
        for name, value in attrs.items():
            if name == "id":
                if value in self.ids:
                    self.duplicate_ids.append(value)
                self.ids.add(value)
            if name in ("href", "src"):
                self.hrefs.append(value)
            if name.startswith("on") or name in ("src", "action", "srcdoc"):
                self.bad_attrs.append((tag, name, value))

    def handle_data(self, data):
        self.text.append(data)
        if self.current_article is not None:
            self.article_text[self.current_article].append(data)

    def handle_endtag(self, tag):
        if tag == "article":
            self.current_article = None


def parsed(html):
    parser = PageParser()
    parser.feed(html)
    parser.close()
    return parser


class PaperCatalogHTMLTests(unittest.TestCase):
    def test_yepes_requires_canonical_row(self):
        with self.assertRaisesRegex(ValueError, "canonical paper in the catalog"):
            render_catalog(catalog(doi="10.3390/en19153621"),
                           yepes_evidence=("unused", "0" * 64, "unused-root"))

    def test_incomplete_yepes_options_no_output(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            with self.assertRaises(SystemExit):
                main(["--catalog", str(root / "unused.json"),
                      "--output", str(root / "out.html"), "--yepes-result", "unused.json"])
            self.assertFalse((root / "out.html").exists())

    def test_yepes_actual_panel_if_available(self):
        path = os.getenv("OEAL_YEPES_EVIDENCE_RESULT")
        digest = os.getenv("OEAL_YEPES_EVIDENCE_SHA256")
        source_root = os.getenv("OEAL_YEPES_EVIDENCE_SOURCE")
        if not path or not digest or not source_root:
            self.skipTest("Operator-supplied exact Yepes aggregate/source omitted")
        document = catalog(doi="10.1109/tie.2026.3688838")
        baseline = render_catalog(document)
        opt = (path, digest, source_root)
        page = render_catalog(document, yepes_evidence=opt)
        self.assertEqual(page, render_catalog(document, yepes_evidence=opt))
        self.assertEqual(page.count('data-local-evidence="selected-artifact-binding"'), 1)
        self.assertEqual(page.count("not_evaluated_by_catalog"),
                         baseline.count("not_evaluated_by_catalog"))
        self.assertNotIn(str(Path(path).resolve()), page)
        self.assertNotIn(str(Path(source_root).resolve()), page)
        parser = parsed(page)
        self.assertFalse(parser.duplicate_ids)
        self.assertFalse(parser.bad_attrs)

    def test_wang_rst_requires_canonical_row_and_complete_options(self):
        with self.assertRaisesRegex(ValueError, "canonical fixed24 paper"):
            render_catalog(catalog(doi="10.3390/en19153621"),
                           wang_rst_evidence=("unused", "0" * 64))
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            with self.assertRaises(SystemExit):
                main(["--catalog", str(root / "unused.json"),
                      "--output", str(root / "out.html"), "--wang-rst-evidence", "unused"])
            self.assertFalse((root / "out.html").exists())

    def test_wang_rst_actual_panel_if_available(self):
        root = os.getenv("OEAL_WANG_RST_EVIDENCE_ROOT")
        if not root:
            self.skipTest("Operator-supplied pinned Wang RST run omitted")
        from tools.workbench.paper_wang_rst_fig15_evidence import RECEIPT_SHA

        document = catalog(doi="10.1631/fitee.1601390")
        opt = (root, RECEIPT_SHA)
        page = render_catalog(document, wang_rst_evidence=opt)
        self.assertEqual(page, render_catalog(document, wang_rst_evidence=opt))
        self.assertEqual(page.count('data-local-evidence="selected-artifact-binding"'), 1)
        self.assertIn(RECEIPT_SHA, page)
        self.assertNotIn(str(Path(root).resolve()), page)
        self.assertFalse(parsed(page).duplicate_ids)

    def test_han_and_zezula_dtm_require_canonical_rows(self):
        d = catalog(doi="10.3390/en19153621")
        for opt in (
            {"han_evidence": ("unused", "0" * 64, "unused-pdf")},
            {"zezula_dtm_evidence": ("unused", "0" * 64, "unused-root")},
        ):
            with self.assertRaisesRegex(ValueError, "canonical"):
                render_catalog(d, **opt)

    def test_han_and_zezula_dtm_incomplete_options_no_output(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            for flag in ("--han-result", "--zezula-dtm-result"):
                with self.assertRaises(SystemExit):
                    main(["--catalog", str(root / "unused.json"),
                          "--output", str(root / "out.html"), flag, "unused"])
                self.assertFalse((root / "out.html").exists())

    def test_han_actual_historical_panel_if_available(self):
        path = os.getenv("OEAL_HAN_FULL_EVIDENCE_RESULT")
        pdf = os.getenv("OEAL_HAN_PDF")
        if not path or not pdf:
            self.skipTest("Operator-supplied exact Han aggregate/source omitted")
        from tools.workbench.paper_han_full_adrc_evidence import REVIEWED_RESULT_SHA

        document = catalog()
        opt = (path, REVIEWED_RESULT_SHA, pdf)
        page = render_catalog(document, include_historical=True, han_evidence=opt)
        self.assertEqual(
            page, render_catalog(document, include_historical=True, han_evidence=opt)
        )
        self.assertEqual(page.count('data-local-evidence="selected-artifact-binding"'), 1)
        self.assertIn(REVIEWED_RESULT_SHA, page)
        self.assertNotIn(str(Path(path).resolve()), page)
        self.assertNotIn(str(Path(pdf).resolve()), page)

    def test_zezula_dtm_actual_panel_if_available(self):
        path = os.getenv("OEAL_ZEZULA_DTM_EVIDENCE_RESULT")
        root = os.getenv("OEAL_ZEZULA_DTM_EVIDENCE_SOURCE")
        if not path or not root:
            self.skipTest("Operator-supplied pinned Zezula DTM aggregate/source omitted")
        from tools.workbench.paper_zezula_isc_dtm_evidence import REVIEWED_RESULT_SHA

        document = catalog(doi="10.1109/tie.2025.3591680")
        opt = (path, REVIEWED_RESULT_SHA, root)
        page = render_catalog(document, zezula_dtm_evidence=opt)
        self.assertEqual(page, render_catalog(document, zezula_dtm_evidence=opt))
        self.assertEqual(page.count('data-local-evidence="selected-artifact-binding"'), 1)
        self.assertIn(REVIEWED_RESULT_SHA, page)
        self.assertNotIn(str(Path(path).resolve()), page)
        self.assertNotIn(str(Path(root).resolve()), page)

    def test_wensing_mtpa_long_require_canonical_rows(self):
        d = catalog(doi="10.3390/en19153621")
        cases = [
            {"wensing_evidence": ("unused", "0" * 64, "unused-pdf")},
            {"mtpa_evidence": ("unused", "0" * 64)},
            {"long_evidence": ("unused", "0" * 64, "unused-root")},
        ]
        for opt in cases:
            with self.assertRaisesRegex(ValueError, "canonical"):
                render_catalog(d, **opt)

    def test_wensing_mtpa_long_incomplete_options_no_output(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            for flag in ("--wensing-result", "--mtpa-evidence", "--long-result"):
                with self.assertRaises(SystemExit):
                    main(["--catalog", str(root / "unused.json"),
                          "--output", str(root / "out.html"), flag, "unused"])
                self.assertFalse((root / "out.html").exists())

    def test_wensing_actual_historical_panel_if_available(self):
        path = os.getenv("OEAL_WENSING_EVIDENCE_RESULT")
        pdf = os.getenv("OEAL_WENSING_PDF")
        if not path or not pdf:
            self.skipTest("Operator-supplied exact Wensing aggregate/source omitted")
        from tools.workbench.paper_wensing_unilateral_evidence import REVIEWED_RESULT_SHA

        document = catalog()
        opt = (path, REVIEWED_RESULT_SHA, pdf)
        page = render_catalog(document, include_historical=True, wensing_evidence=opt)
        self.assertEqual(
            page, render_catalog(document, include_historical=True, wensing_evidence=opt)
        )
        self.assertEqual(page.count('data-local-evidence="selected-artifact-binding"'), 1)
        self.assertIn(REVIEWED_RESULT_SHA, page)
        self.assertNotIn(str(Path(path).resolve()), page)
        self.assertNotIn(str(Path(pdf).resolve()), page)
        self.assertFalse(parsed(page).duplicate_ids)

    def test_mtpa_actual_panel_if_available(self):
        root = os.getenv("OEAL_MTPA_EVIDENCE_ROOT")
        if not root:
            self.skipTest("Operator-supplied pinned MTPA run omitted")
        from tools.workbench.paper_mtpa_standstill_evidence import RECEIPT_SHA

        document = catalog(doi="10.3390/electronics13040699")
        opt = (root, RECEIPT_SHA)
        page = render_catalog(document, mtpa_evidence=opt)
        self.assertEqual(page, render_catalog(document, mtpa_evidence=opt))
        self.assertEqual(page.count('data-local-evidence="selected-artifact-binding"'), 1)
        self.assertIn(RECEIPT_SHA, page)
        self.assertNotIn(str(Path(root).resolve()), page)
        self.assertFalse(parsed(page).duplicate_ids)

    def test_long_actual_panel_if_available(self):
        path = os.getenv("OEAL_LONG_REGEN_EVIDENCE_RESULT")
        root = os.getenv("OEAL_LONG_REGEN_EVIDENCE_SOURCE")
        if not path or not root:
            self.skipTest("Operator-supplied exact Long aggregate/source omitted")
        from tools.workbench.paper_long_regen_evidence import REVIEWED_RESULT_SHA

        document = catalog(doi="10.3390/wevj17110612")
        opt = (path, REVIEWED_RESULT_SHA, root)
        page = render_catalog(document, long_evidence=opt)
        self.assertEqual(page, render_catalog(document, long_evidence=opt))
        self.assertEqual(page.count('data-local-evidence="selected-artifact-binding"'), 1)
        self.assertIn(REVIEWED_RESULT_SHA, page)
        self.assertNotIn(str(Path(path).resolve()), page)
        self.assertNotIn(str(Path(root).resolve()), page)
        self.assertFalse(parsed(page).duplicate_ids)

    def test_mare_requires_canonical_row_and_complete_options(self):
        d = catalog(doi="10.3390/en19153621")
        with self.assertRaisesRegex(ValueError, "canonical paper in the catalog"):
            render_catalog(d, mare_evidence=("unused", "0" * 64, "unused-pdf"))
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            with self.assertRaises(SystemExit):
                main(["--catalog", str(root / "unused.json"),
                      "--output", str(root / "out.html"), "--mare-result", "unused"])
            self.assertFalse((root / "out.html").exists())

    def test_mare_actual_panel_if_available(self):
        path = os.getenv("OEAL_MARE_PANEL_RESULT")
        sha = os.getenv("OEAL_MARE_PANEL_SHA256")
        pdf = os.getenv("OEAL_MARE_PANEL_PDF")
        if not path or not sha or not pdf:
            self.skipTest("Operator-supplied exact Mare aggregate/source omitted")
        document = catalog(doi="10.3390/aerospace9060314")
        baseline = render_catalog(document)
        opt = (path, sha, pdf)
        page = render_catalog(document, mare_evidence=opt)
        self.assertEqual(page, render_catalog(document, mare_evidence=opt))
        self.assertEqual(page.count('data-local-evidence="selected-artifact-binding"'), 1)
        self.assertEqual(page.count("not_evaluated_by_catalog"),
                         baseline.count("not_evaluated_by_catalog"))
        self.assertNotIn(str(Path(path).resolve()), page)
        self.assertNotIn(str(Path(pdf).resolve()), page)
        self.assertFalse(parsed(page).duplicate_ids)

    def test_lugre_and_wrobel_require_canonical_rows(self):
        d = catalog(doi="10.3390/en19153621")
        with self.assertRaisesRegex(ValueError, "canonical classic36 paper"):
            render_catalog(d, lugre_evidence=("unused", "0" * 64, "unused-pdf"))
        with self.assertRaisesRegex(ValueError, "canonical fixed24 paper"):
            render_catalog(d, wrobel_evidence=("unused", "0" * 64))

    def test_lugre_and_wrobel_incomplete_options_no_output(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            for option in ("--lugre-result", "--wrobel-evidence"):
                with self.assertRaises(SystemExit):
                    main(["--catalog", str(root / "unused.json"),
                          "--output", str(root / "out.html"), option, "unused"])
                self.assertFalse((root / "out.html").exists())

    def test_historical_lugre_panel_if_available(self):
        path = os.getenv("OEAL_LUGRE_EVIDENCE_RESULT")
        pdf = os.getenv("OEAL_LUGRE_PDF")
        if not path or not pdf:
            self.skipTest("Operator-supplied exact LuGre aggregate/source omitted")
        from tools.workbench.paper_lugre_velocity_evidence import REVIEWED_RESULT_SHA

        opt = (path, REVIEWED_RESULT_SHA, pdf)
        document = catalog()
        page = render_catalog(document, include_historical=True, lugre_evidence=opt)
        self.assertEqual(
            page, render_catalog(document, include_historical=True, lugre_evidence=opt)
        )
        self.assertEqual(page.count('data-local-evidence="selected-artifact-binding"'), 1)
        self.assertIn(REVIEWED_RESULT_SHA, page)
        self.assertNotIn(str(Path(path).resolve()), page)
        self.assertNotIn(str(Path(pdf).resolve()), page)
        self.assertFalse(parsed(page).duplicate_ids)

    def test_wrobel_actual_panel_if_available(self):
        root = os.getenv("OEAL_WROBEL_EVIDENCE_ROOT")
        if not root:
            self.skipTest("Operator-supplied pinned Wrobel run omitted")
        from tools.workbench.paper_wrobel_evidence import RECEIPT_SHA

        document = catalog(doi="10.3390/en18236113")
        opt = (root, RECEIPT_SHA)
        page = render_catalog(document, wrobel_evidence=opt)
        self.assertEqual(page, render_catalog(document, wrobel_evidence=opt))
        self.assertEqual(page.count('data-local-evidence="selected-artifact-binding"'), 1)
        self.assertIn(RECEIPT_SHA, page)
        self.assertNotIn(str(Path(root).resolve()), page)
        self.assertFalse(parsed(page).duplicate_ids)

    def test_jakobeit_requires_canonical_row(self):
        with self.assertRaisesRegex(ValueError, "canonical paper in the catalog"):
            render_catalog(catalog(doi="10.3390/en19153621"),
                           jakobeit_evidence=("unused", "0" * 64, "unused-root"))

    def test_jakobeit_incomplete_options_no_output(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            with self.assertRaises(SystemExit):
                main(["--catalog", str(root / "unused.json"),
                      "--output", str(root / "out.html"), "--jakobeit-result", "unused.json"])
            self.assertFalse((root / "out.html").exists())

    def test_jakobeit_actual_panel_if_available(self):
        path = os.getenv("OEAL_JAKOBEIT_EVIDENCE_RESULT")
        root = os.getenv("OEAL_JAKOBEIT_EVIDENCE_SOURCE")
        if not path or not root:
            self.skipTest("Operator-supplied exact Jakobeit aggregate/source omitted")
        from tools.workbench.paper_jakobeit_mrl_evidence import REVIEWED_RESULT_SHA

        document = catalog(doi="10.1109/tpel.2023.3256424")
        baseline = render_catalog(document)
        opt = (path, REVIEWED_RESULT_SHA, root)
        page = render_catalog(document, jakobeit_evidence=opt)
        self.assertEqual(page, render_catalog(document, jakobeit_evidence=opt))
        self.assertEqual(page.count('data-local-evidence="selected-artifact-binding"'), 1)
        self.assertEqual(page.count("not_evaluated_by_catalog"),
                         baseline.count("not_evaluated_by_catalog"))
        self.assertNotIn(str(Path(path).resolve()), page)
        self.assertNotIn(str(Path(root).resolve()), page)
        self.assertFalse(parsed(page).duplicate_ids)

    def test_wu_requires_canonical_row(self):
        with self.assertRaisesRegex(ValueError, "canonical paper in the catalog"):
            render_catalog(catalog(doi="10.3390/en19153621"),
                           wu_evidence=("unused", "0" * 64, "unused-pdf"))

    def test_wu_incomplete_options_no_output(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            with self.assertRaises(SystemExit):
                main(["--catalog", str(root / "unused.json"),
                      "--output", str(root / "out.html"), "--wu-result", "unused.json"])
            self.assertFalse((root / "out.html").exists())

    def test_wu_actual_panel_if_available(self):
        path = os.getenv("OEAL_WU_HRPWM_EVIDENCE_RESULT")
        pdf = os.getenv("OEAL_WU_HRPWM_PDF")
        if not path or not pdf:
            self.skipTest("Operator-supplied exact Wu aggregate/source omitted")
        from tools.workbench.paper_wu_hrpwm_evidence import REVIEWED_RESULT_SHA

        document = catalog(doi="10.3390/act14040181")
        baseline = render_catalog(document)
        opt = (path, REVIEWED_RESULT_SHA, pdf)
        page = render_catalog(document, wu_evidence=opt)
        self.assertEqual(page, render_catalog(document, wu_evidence=opt))
        self.assertEqual(page.count('data-local-evidence="selected-artifact-binding"'), 1)
        self.assertEqual(page.count("not_evaluated_by_catalog"),
                         baseline.count("not_evaluated_by_catalog"))
        self.assertNotIn(str(Path(path).resolve()), page)
        self.assertNotIn(str(Path(pdf).resolve()), page)
        self.assertFalse(parsed(page).duplicate_ids)

    def test_liu_cta_requires_canonical_row(self):
        with self.assertRaisesRegex(ValueError, "canonical fixed24 paper"):
            render_catalog(catalog(doi="10.3390/en19153621"),
                           liu_cta_evidence=("unused", "0" * 64))

    def test_liu_cta_incomplete_pair_no_output(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            with self.assertRaises(SystemExit):
                main(["--catalog", str(root / "unused.json"),
                      "--output", str(root / "out.html"), "--liu-cta-evidence", "unused"])
            self.assertFalse((root / "out.html").exists())

    def test_liu_cta_actual_panel_if_available(self):
        root = os.getenv("OEAL_LIU_CTA_EVIDENCE_ROOT")
        if not root:
            self.skipTest("Operator-supplied pinned Liu CTA run omitted")
        from tools.workbench.paper_liu_cta_evidence import RECEIPT_SHA

        document = catalog(doi="10.3390/en17122974")
        baseline = render_catalog(document)
        opt = (root, RECEIPT_SHA)
        page = render_catalog(document, liu_cta_evidence=opt)
        self.assertEqual(page, render_catalog(document, liu_cta_evidence=opt))
        self.assertEqual(page.count('data-local-evidence="selected-artifact-binding"'), 1)
        self.assertEqual(page.count("not_evaluated_by_catalog"),
                         baseline.count("not_evaluated_by_catalog"))
        self.assertNotIn(str(Path(root).resolve()), page)
        self.assertIn("800 万", page)
        self.assertFalse(parsed(page).duplicate_ids)

    def test_zezula_requires_canonical_row(self):
        with self.assertRaisesRegex(ValueError, "canonical paper in the catalog"):
            render_catalog(catalog(doi="10.3390/en19153621"),
                           zezula_evidence=("unused", "0" * 64, "unused-root"))

    def test_incomplete_zezula_options_no_output(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            with self.assertRaises(SystemExit):
                main(["--catalog", str(root / "unused.json"),
                      "--output", str(root / "out.html"), "--zezula-result", "unused.json"])
            self.assertFalse((root / "out.html").exists())

    def test_zezula_actual_panel_if_available(self):
        path = os.getenv("OEAL_ZEZULA_EVIDENCE_RESULT")
        source_root = os.getenv("OEAL_ZEZULA_EVIDENCE_SOURCE")
        if not path or not source_root:
            self.skipTest("Operator-supplied exact Zezula aggregate/source omitted")
        from tools.workbench.paper_zezula_evidence import REVIEWED_RESULT_SHA

        document = catalog(doi="10.1109/tie.2026.3755345")
        baseline = render_catalog(document)
        opt = (path, REVIEWED_RESULT_SHA, source_root)
        page = render_catalog(document, zezula_evidence=opt)
        self.assertEqual(page, render_catalog(document, zezula_evidence=opt))
        self.assertEqual(page.count('data-local-evidence="selected-artifact-binding"'), 1)
        self.assertEqual(page.count("not_evaluated_by_catalog"),
                         baseline.count("not_evaluated_by_catalog"))
        self.assertNotIn(str(Path(path).resolve()), page)
        self.assertNotIn(str(Path(source_root).resolve()), page)
        parser = parsed(page)
        self.assertFalse(parser.duplicate_ids)
        self.assertFalse(parser.bad_attrs)

    def test_liu_requires_canonical_row(self):
        with self.assertRaisesRegex(ValueError, "canonical paper in the catalog"):
            render_catalog(catalog(doi="10.3390/en19153621"),
                           liu_evidence=("unused", "0" * 64, "0.66"))

    def test_incomplete_liu_options_no_output(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            with self.assertRaises(SystemExit):
                main(["--catalog", str(root / "unused.json"),
                      "--output", str(root / "out.html"), "--liu-case", "0.66"])
            self.assertFalse((root / "out.html").exists())

    def test_liu_actual_panel_if_available(self):
        path = os.getenv("OEAL_LIU_EVIDENCE_TEST_RESULT")
        digest = os.getenv("OEAL_LIU_EVIDENCE_TEST_SHA256")
        if not path or not digest:
            self.skipTest("Operator-supplied exact Liu aggregate omitted")
        document = catalog(doi="10.3390/machines14080896")
        baseline = render_catalog(document)
        opt = (path, digest, "0.66")
        page = render_catalog(document, liu_evidence=opt)
        self.assertEqual(page, render_catalog(document, liu_evidence=opt))
        self.assertEqual(page.count('data-local-evidence="selected-artifact-binding"'), 1)
        self.assertEqual(page.count("not_evaluated_by_catalog"),
                         baseline.count("not_evaluated_by_catalog"))
        self.assertNotIn(str(Path(path).resolve()), page)
        parser = parsed(page)
        self.assertFalse(parser.duplicate_ids)
        self.assertFalse(parser.bad_attrs)

    def test_kang_local_projection_requires_canonical_row(self):
        with self.assertRaisesRegex(ValueError, "canonical paper in the catalog"):
            render_catalog(catalog(doi="10.3390/en13061458"),
                           kang_evidence=("unused", "0" * 64, "B-750"))

    def test_incomplete_kang_options_no_output(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            with self.assertRaises(SystemExit):
                main(["--catalog", str(root / "unused.json"),
                      "--output", str(root / "out.html"), "--kang-case", "B-750"])
            self.assertFalse((root / "out.html").exists())

    def test_kang_actual_opt_in_panel_if_available(self):
        root = os.getenv("OEAL_KANG_EVIDENCE_TEST_ROOT")
        digest = os.getenv("OEAL_KANG_EVIDENCE_TEST_SHA256")
        if not root or not digest:
            self.skipTest("Operator-supplied exact Kang result omitted")
        document = catalog(doi="10.3390/en19153621")
        baseline = render_catalog(document)
        opt = (root, digest, "B-750")
        page = render_catalog(document, kang_evidence=opt)
        self.assertEqual(page, render_catalog(document, kang_evidence=opt))
        self.assertEqual(page.count('data-local-evidence="selected-artifact-binding"'), 1)
        self.assertEqual(page.count("not_evaluated_by_catalog"),
                         baseline.count("not_evaluated_by_catalog"))
        self.assertNotIn(str(Path(root).resolve()), page)
        parser = parsed(page)
        self.assertFalse(parser.duplicate_ids)
        self.assertFalse(parser.bad_attrs)

    def test_gier_local_projection_requires_canonical_row(self):
        with self.assertRaisesRegex(ValueError, "canonical fixed24 paper"):
            render_catalog(catalog(doi="10.3390/en13061458"), gier_evidence="unused.zip")

    def test_gier_actual_opt_in_panel_if_available(self):
        archive = os.getenv("OEAL_GIER_EQ13_ARCHIVE")
        if not archive:
            self.skipTest("Operator-supplied sealed Gier evidence archive not configured")
        document = catalog(doi="10.3390/en17236096")
        baseline = render_catalog(document)
        page = render_catalog(document, gier_evidence=archive)
        self.assertEqual(page, render_catalog(document, gier_evidence=archive))
        self.assertNotIn("data-evidence=", baseline)
        self.assertEqual(page.count('data-local-evidence="selected-artifact-binding"'), 1)
        self.assertIn("gier-eq13-archived-aggregate", page)
        self.assertIn("163.364", page)
        self.assertNotIn(str(Path(archive).resolve()), page)
        self.assertEqual(page.count("not_evaluated_by_catalog"),
                         baseline.count("not_evaluated_by_catalog"))
        parser = parsed(page)
        self.assertFalse(parser.duplicate_ids)
        self.assertFalse(parser.bad_attrs)

    def test_actual_catalog_exact_rows_and_offline_navigation(self):
        queue = build_queue(load_batches(FIXTURES))
        document = catalog(queue=queue)
        page = render_catalog(document)
        self.assertEqual(page, render_catalog(document))
        parser = parsed(page)
        self.assertEqual(len(parser.articles), CATALOG_COUNT)
        self.assertEqual(
            Counter(row["data-cohort"] for row in parser.articles),
            {"frontier_dec30": FRONTIER_COUNT, "classic36": CLASSIC_CATALOG_COUNT,
             "fixed24": FIXED_CATALOG_COUNT},
        )
        self.assertEqual(
            {row["data-doi"] for row in parser.articles},
            {row["doi"] for row in document["entries"]},
        )
        self.assertFalse(parser.duplicate_ids)
        self.assertFalse(parser.bad_attrs)
        self.assertTrue(all(h.startswith("#") and h[1:] in parser.ids for h in parser.hrefs))
        self.assertFalse(set(parser.tags) & {"script", "iframe", "object", "embed", "form"})
        self.assertIn("not_evaluated_by_catalog", page)
        self.assertEqual(page.count("not_evaluated_by_catalog"), 4 * CATALOG_COUNT)
        self.assertEqual(page.count("not_loaded_or_verified"), CATALOG_COUNT)
        self.assertIn("--confirm-authorized-private-use", page)
        self.assertIn("--noncommercial-research", page)
        self.assertIn("view.json", page)
        self.assertIn("evidence.json", page)
        self.assertNotIn("libfile_", page)

    def test_pipeline_overview_partition_matches_declared_scope(self):
        from benchmarks.paper_inventory import classic_inventory

        document = catalog()
        page = render_catalog(document, include_historical=True)
        rows = document["entries"]
        expected = {
            "blocked": sum(r["entrypoint"] is None for r in rows),
            "native": sum(r["entrypoint"] is not None and "native-model" in r["pipeline_stages"]
                          for r in rows),
        }
        expected["bounded"] = len(rows) - sum(expected.values())
        expected["local-evidence"] = 0
        observed = {
            name: int(count) for name, count in
            re.findall(r'data-portfolio-availability="([^"]+)" data-count="(\d+)"', page)
        }
        self.assertEqual(observed, expected)
        pending = sum(r["source_status"] == "exact_source_pending"
                      for r in classic_inventory()[0])
        self.assertIn(f"经典原清单精确 PDF 待核 · {pending}", page)
        self.assertIn("不代表论文已经复现", page)
        a = parsed(page)
        self.assertTrue(all(h.startswith("#") and h[1:] in a.ids for h in a.hrefs))

    def test_stable_catalog_anchors_across_insertions_and_singletons(self):
        first = catalog()
        before = parsed(render_catalog(first))
        old = {row["data-doi"]: row["id"] for row in before.articles}
        # A new reviewed manifest can insert a DOI ahead of the old order.
        # Mock only the manifest authority for this synthetic revision, not
        # the renderer, so its exact-row verification remains in the loop.
        later = copy.deepcopy(first)
        inserted = copy.deepcopy(
            next(r for r in later["entries"] if r["intake_cohort"] == "frontier_dec30")
        )
        inserted["doi"] = "10.0000/insert-before"
        inserted["source_url"] = "https://doi.org/" + inserted["doi"]
        inserted["label"] = "Synthetic new reviewed row (test only)"
        later["entries"].insert(0, inserted)
        later["manifest_sha256"] = "1" * 64
        with patch("tools.workbench.paper_experiments.catalog", return_value=later):
            upgraded = parsed(render_catalog(later))
        new = {row["data-doi"]: row["id"] for row in upgraded.articles}
        self.assertEqual({doi: new[doi] for doi in old}, old)
        self.assertNotIn(new[inserted["doi"]], old.values())
        self.assertFalse(upgraded.duplicate_ids)
        for doi, anchor in old.items():
            self.assertEqual(parsed(render_catalog(catalog(doi=doi))).articles[0]["id"], anchor)
        # Legacy positional aliases are ambiguous, never redirected.
        self.assertFalse(any(re.fullmatch(r"paper-\\d+|historical-.*", v) for v in upgraded.ids))
        self.assertFalse(upgraded.bad_attrs)
        self.assertTrue(all(h.startswith("#") and h[1:] in upgraded.ids for h in upgraded.hrefs))

    def test_stable_portfolio_anchors_on_reorder_and_classic_pointer_correction(self):
        from benchmarks.paper_inventory import classic_inventory, inventory

        document = catalog()
        before = parsed(render_catalog(document, include_historical=True))
        original = {
            (row["data-cohort"], row.get("data-paper-id", row.get("data-doi"))): row["id"]
            for row in before.articles
        }
        fixed, fixed_meta = inventory()
        classic, classic_meta = classic_inventory()
        changed = copy.deepcopy(classic)
        # No supplement for classic 1.1. The corrected source pointer changes
        # the displayed DOI, but the immutable canonical roster identity stays.
        selected = next(r for r in changed if r["id"] == "1.1")
        selected["source_pointer"] = "https://doi.org/10.1234/corrected-pointer"
        with (
            patch(
                "benchmarks.paper_inventory.inventory",
                return_value=(list(reversed(fixed)), fixed_meta),
            ),
            patch(
                "benchmarks.paper_inventory.classic_inventory",
                return_value=(list(reversed(changed)), classic_meta),
            ),
        ):
            after = parsed(render_catalog(document, include_historical=True))
        current = {
            (row["data-cohort"], row.get("data-paper-id", row.get("data-doi"))): row["id"]
            for row in after.articles
        }
        self.assertNotEqual(
            [row["id"] for row in before.articles], [row["id"] for row in after.articles]
        )
        self.assertEqual(original, current)
        corrected = next(
            r
            for r in after.articles
            if r["data-cohort"] == "classic36" and r["data-paper-id"] == "1.1"
        )
        self.assertEqual(corrected["id"], "paper-classic36-roster-1-1")
        self.assertEqual(corrected["data-doi"], "10.1234/corrected-pointer")
        self.assertTrue(all(h.startswith("#") and h[1:] in after.ids for h in after.hrefs))
        self.assertFalse(after.duplicate_ids)
        self.assertFalse(after.bad_attrs)
        # Standalone supplement links resolve to the canonical parent row,
        # not an additional nested article or positional alias.
        for row in document["entries"]:
            ref = row["cohort_ref"]
            if ref is not None:
                standalone = parsed(render_catalog(catalog(doi=row["doi"]))).articles[0]
                key = (row["intake_cohort"], ref["id"])
                self.assertEqual(standalone["id"], original[key])
        self.assertEqual(after.supplements, before.supplements)

    def test_anchor_encoding_is_injective_and_fail_closed(self):
        a = _paper_anchor("frontier_dec30", "10.1234/a-b")
        b = _paper_anchor("frontier_dec30", "10.1234/a/b")
        self.assertNotEqual(a, b)
        self.assertEqual(a, _paper_anchor("frontier_dec30", "10.1234/A-B"))
        self.assertNotEqual(a, _paper_anchor("fixed24", "10.1234/a-b"))
        self.assertTrue(re.fullmatch(r"[a-z0-9_-]+", a))
        self.assertEqual("10.1234/a-b", bytes.fromhex(a.split("-doi-")[1]).decode("ascii"))
        for bad in ("10.1234/bad#fragment", "", "javascript:alert(1)"):
            with self.assertRaises(ValueError):
                _paper_anchor("frontier_dec30", bad)
        with self.assertRaises(ValueError):
            _paper_anchor("classic36", "1/3")
        # The renderer guards the final ID space even if a future helper
        # accidentally returns an already-used section or row anchor.
        with (
            patch("tools.workbench.paper_experiments._paper_anchor", return_value="frontier_dec30"),
            self.assertRaisesRegex(ValueError, "duplicate canonical HTML anchor"),
        ):
            render_catalog(catalog())

    def test_external_queue_title_is_escaped_not_executed(self):
        attack = '</article><script>alert("x")</script><img src=x onerror="alert(1)"> &'
        doi = "10.3390/en19215286"
        q = build_queue(
            [
                {
                    "source": "publisher",
                    "query": "source-title safety regression",
                    "status": "ok",
                    "url": "https://example.org/public-metadata",
                    "records": [{"doi": doi, "title": attack, "year": 2026}],
                }
            ]
        )
        document = catalog(queue=q, doi=doi)
        self.assertEqual(document["entries"][0]["queue_metadata"]["title"], attack)
        page = render_catalog(document)
        parser = parsed(page)
        self.assertEqual(len(parser.articles), 1)
        self.assertEqual(parser.articles[0]["data-doi"], doi)
        self.assertIn(attack, "".join(parser.text))
        self.assertNotIn("<script>", page)
        self.assertNotIn("<img ", page)
        self.assertFalse(parser.bad_attrs)
        self.assertIn("&lt;script&gt;", page)

    def test_gates_scope_and_entrypoint_mutation_rejected(self):
        for key, value in (
            ("gates", {"algorithm": "pass"}),
            ("receipt_state", "verified"),
            ("scientific_acceptance", "accepted"),
            ("availability", "run_success"),
            ("source_url", "javascript:alert(1)"),
            ("expected_artifacts", ["/private/source.csv"]),
            ("scope", "invented closed loop"),
        ):
            with self.subTest(key=key):
                d = copy.deepcopy(catalog())
                d["entries"][0][key] = value
                with self.assertRaises(ValueError):
                    render_catalog(d)

    def test_queue_binding_mismatch_rejected(self):
        queue = build_queue(load_batches(FIXTURES))
        doc = catalog(queue=queue)
        match = next(row for row in doc["entries"] if row["queue_metadata"] is not None)
        for key, value in (("doi", "10.0000/not-the-paper"), ("evidence_level", "hardware")):
            d = copy.deepcopy(doc)
            next(row for row in d["entries"] if row["doi"] == match["doi"])["queue_metadata"][
                key
            ] = value
            with self.assertRaises(ValueError):
                render_catalog(d)
        d = copy.deepcopy(doc)
        d["queue_sha256"] = None
        with self.assertRaises(ValueError):
            render_catalog(d)

    def test_duplicate_partial_and_wrong_manifest_rejected(self):
        for variant in ("duplicate", "partial", "manifest", "unknown"):
            with self.subTest(variant=variant):
                d = copy.deepcopy(catalog())
                if variant == "duplicate":
                    d["entries"][1] = d["entries"][0]
                elif variant == "partial":
                    d["entries"] = d["entries"][:3]
                elif variant == "manifest":
                    d["manifest_sha256"] = "0" * 64
                else:
                    d["entries"][0]["private_data"] = "not a public field"
                with self.assertRaises(ValueError):
                    render_catalog(d)

    def test_portfolio_actual_historical_gates_and_no_duplicate_supplements(self):
        from benchmarks.paper_inventory import classic_inventory, inventory

        queue = build_queue(load_batches(FIXTURES))
        document = catalog(queue=queue)
        page = render_catalog(document, include_historical=True)
        self.assertEqual(page, render_catalog(document, include_historical=True))
        parser = parsed(page)
        self.assertEqual(len(parser.articles), PORTFOLIO_COUNT)
        self.assertEqual(parser.supplements, HISTORICAL_SUPPLEMENT_COUNT)
        self.assertEqual(
            Counter(row["data-cohort"] for row in parser.articles),
            {"frontier_dec30": FRONTIER_COUNT, "classic36": 36, "fixed24": 24},
        )
        self.assertFalse(parser.duplicate_ids)
        self.assertFalse(parser.bad_attrs)
        self.assertTrue(all(h.startswith("#") and h[1:] in parser.ids for h in parser.hrefs))
        self.assertEqual(page.count("data-historical-gate="), 60 * 4)
        self.assertEqual(page.count("not_evaluated_by_catalog"), CATALOG_COUNT * 4)
        self.assertEqual(page.count("not_loaded_or_verified"), CATALOG_COUNT)
        self.assertIn(
            f"<strong>{len(queue['candidates'])}</strong><br>检索 DOI（仅元数据，独立计数）", page
        )
        self.assertIn(f"<strong>{PORTFOLIO_COUNT}</strong><br>本页论文总数（不重复计补充）", page)
        by_key = {
            (r["data-cohort"], r["data-paper-id"]): " ".join(parser.article_text[r["id"]])
            for r in parser.articles
            if "data-paper-id" in r
        }
        fixed, _ = inventory()
        fixed = [r for r in fixed if r["in_fixed_24"]]
        classic, _ = classic_inventory()
        self.assertEqual(len(by_key), 60)
        for row in fixed:
            card = by_key["fixed24", row["doi"]]
            for field in ("algorithm", "integration", "publication", "hardware"):
                self.assertIn(row[field], card)
            if row["latest_scoped_receipt_sha256"]:
                self.assertNotIn(row["latest_scoped_receipt_sha256"], page)
        for row in classic:
            card = by_key["classic36", row["id"]]
            for field in (
                "algorithm_gate",
                "native_gate",
                "publication_gate",
                "hardware_gate",
                "source_status",
                "source_edition",
            ):
                self.assertIn(row[field], card)
            if row["source_artifact_sha256"]:
                self.assertNotIn(row["source_artifact_sha256"], page)
            if row["scoped_evidence_fingerprint"]:
                self.assertNotIn(row["scoped_evidence_fingerprint"], page)
        self.assertIn("exact_source_pending", by_key["classic36", "1.3"])
        self.assertIn("indexed_exact_text_transcription", by_key["classic36", "1.3"])
        self.assertIn("exact_source_pending", by_key["classic36", "8.6"])
        self.assertIn("indexed_exact_text_verified", by_key["classic36", "8.6"])
        self.assertIn("Xiang experimental source-figure calibration audit",
                      by_key["fixed24", "10.3390/electronics15122722"])
        self.assertIn("He experimental display-activation diagnostic",
                      by_key["fixed24", "10.3390/s26031072"])
        self.assertIn("Gao Fig.2 held friction plot-branch diagnostic",
                      by_key["classic36", "6.2"])
        self.assertIn("Wallscheid source histogram bias consistency",
                      by_key["classic36", "9.1"])
        self.assertIn("TNN actual author data: reciprocal thermal-rate constraint audit",
                      by_key["fixed24", "10.1016/j.engappai.2022.105537"])
        self.assertIn("Wang joint ADRC original measurement-display and reported-ratio audit",
                      by_key["fixed24", "10.3390/app15105476"])
        self.assertIn("Yuan PIN source speed-ramp and failed amplitude comparison",
                      by_key["fixed24", "10.1109/tie.2025.3567673"])
        self.assertIn("Hu FSCD Fig13 source per-epoch holdout comparison",
                      by_key["fixed24", "10.1109/tte.2025.3619989"])
        self.assertIn("Zwerger EKF original HIL plateau and operation-count display audit",
                      by_key["fixed24", "10.1016/j.isatra.2024.12.037"])
        self.assertIn("OLTEM Fig12 independent actual-data holdout fingerprint",
                      by_key["fixed24", "10.3390/ai6080173"])

    def test_portfolio_requires_full_catalog_and_keeps_unverified_queue_count_unknown(self):
        page = render_catalog(catalog(), include_historical=True)
        self.assertIn("<strong>未核对</strong><br>检索 DOI（仅元数据，独立计数）", page)
        with self.assertRaises(ValueError):
            render_catalog(catalog(doi="10.3390/en19215286"), include_historical=True)
        forged = catalog(queue=build_queue(load_batches(FIXTURES)))
        next(r for r in forged["entries"] if r["queue_metadata"])["queue_metadata"]["title"] = (
            "changed but claims pinned local queue digest"
        )
        with self.assertRaises(ValueError):
            render_catalog(forged, include_historical=True)

    def test_portfolio_cli_parses_flag_and_exclusive_output(self):
        queue = build_queue(load_batches(FIXTURES))
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "catalog.json"
            output = root / "portfolio.html"
            source.write_text(json.dumps(catalog(queue=queue)), encoding="utf-8")
            args = ["--catalog", str(source), "--output", str(output), "--include-historical"]
            self.assertEqual(main(args), 0)
            self.assertEqual(
                len(parsed(output.read_text(encoding="utf-8")).articles), PORTFOLIO_COUNT
            )
            with self.assertRaises(FileExistsError):
                main(args)


if __name__ == "__main__":
    unittest.main()

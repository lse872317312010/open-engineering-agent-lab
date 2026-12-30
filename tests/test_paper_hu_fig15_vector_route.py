"""Opt-in Hu archive display; common route never reruns the science."""

import copy
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from oeal.paper_experiments import catalog, load_manifest
from tools.workbench import paper_hu_fig13_evidence as prior
from tools.workbench import paper_hu_fig15_vector_evidence as evidence
from tools.workbench.paper_experiments import main, render_catalog

MARKER = 'data-local-evidence="hu-fig15-vector-archive"'


class HuFig15Route(unittest.TestCase):
    def test_default_and_append_order(self):
        document = catalog(doi=evidence.DOI)
        manifest = next(x for x in load_manifest()["entries"] if x["doi"] == evidence.DOI)
        with patch.object(evidence, "load_hu_fig15_vector_projection") as load:
            page = render_catalog(document)
            load.assert_not_called()
            self.assertNotIn(MARKER, page)
        joined = copy.deepcopy(document)
        joined["queue_sha256"] = "1" * 64
        joined["entries"][0].update(queue_match="matched", queue_metadata={
            "doi": evidence.DOI, "title": "Metadata only", "year": 2025,
            "evidence_level": "metadata_only",
        })
        with (
            patch.object(prior, "load_hu_fig13_projection"),
            patch.object(prior, "render_local_hu_fig13", return_value="<p>PRIOR-FIG13</p>"),
            patch.object(evidence, "load_hu_fig15_vector_projection") as load,
            patch.object(evidence, "render_local_hu_fig15_vector") as render,
        ):
            load.return_value = object()
            render.return_value = f'<section {MARKER}>ROUTE FIXTURE ONLY</section>'
            result = render_catalog(joined, hu_fig13_evidence="prior",
                                    hu_fig15_vector_evidence=("a", "b", "c", "d"))
            load.assert_called_once_with("a", "b", "c", "d", manifest)
            render.assert_called_once_with(load.return_value)
            self.assertEqual(result.count(MARKER), 1)
            self.assertLess(result.index("PRIOR-FIG13"), result.index(MARKER))
            self.assertIn("Metadata only", result)
        self.assertEqual(render_catalog(document), page)

    def test_partial_and_wrong_identity(self):
        document = catalog(doi=evidence.DOI)
        for option in ((), ("a",), ("a", "b", "c"), ("a", "b", "c", None)):
            with self.assertRaisesRegex(ValueError, "requires result"):
                render_catalog(document, hu_fig15_vector_evidence=option)
        with (
            patch.object(evidence, "render_local_hu_fig15_vector") as render,
            self.assertRaisesRegex(ValueError, "reviewed Hu Fig15 result required"),
        ):
            render_catalog(document, hu_fig15_vector_evidence=("a", "0" * 64, "c", "d"))
        render.assert_not_called()
        other = next(row["doi"] for row in catalog()["entries"] if row["doi"] != evidence.DOI)
        with self.assertRaisesRegex(ValueError, "canonical fixed24 paper"):
            render_catalog(catalog(doi=other), hu_fig15_vector_evidence=("a", "b", "c", "d"))

    def test_cli_rejects_without_output(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "catalog.json"
            source.write_text(json.dumps(catalog(doi=evidence.DOI)), encoding="utf-8")
            out = root / "page.html"
            args = ["--catalog", str(source), "--output", str(out)]
            with self.assertRaises(SystemExit):
                main([*args, "--local-hu-fig15-vector", "partial"])
            self.assertFalse(out.exists())
            with self.assertRaisesRegex(ValueError, "reviewed Hu Fig15 result required"):
                main([*args, "--local-hu-fig15-vector", "missing", "0" * 64, "missing", "missing"])
            self.assertFalse(out.exists())
            with self.assertRaisesRegex(ValueError, "exact unlinked"):
                main([*args, "--local-hu-fig15-vector", "missing", evidence.RESULT_SHA,
                      "missing", "missing"])
            self.assertFalse(out.exists())
            self.assertEqual(main(args), 0)
            self.assertNotIn(MARKER, out.read_text(encoding="utf-8"))

    @unittest.skipUnless(
        all(os.getenv(k) for k in ("OEAL_HU_FIG15_RESULT", "OEAL_HU_FIG15_PDF",
                                  "OEAL_HU_FIG15_ARCHIVE")),
        "private result/source/archive required",
    )
    def test_actual_source_cli(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            cat = root / "catalog.json"
            cat.write_text(json.dumps(catalog(doi=evidence.DOI)), encoding="utf-8")
            out = root / "page.html"
            option = [os.environ["OEAL_HU_FIG15_RESULT"], evidence.RESULT_SHA,
                      os.environ["OEAL_HU_FIG15_PDF"], os.environ["OEAL_HU_FIG15_ARCHIVE"]]
            with patch.object(evidence.b, "run", side_effect=AssertionError("no science replay")):
                self.assertEqual(main(["--catalog", str(cat), "--output", str(out),
                                       "--local-hu-fig15-vector", *option]), 0)
            page = out.read_text(encoding="utf-8")
            self.assertEqual(page.count(MARKER), 1)
            for token in ("42个可读", "19/42", "23个宽区间", "未重跑物理模型"):
                self.assertIn(token, page)
            for value in (option[0], option[2], option[3], "selected_frequency_comparisons"):
                self.assertNotIn(value, page)

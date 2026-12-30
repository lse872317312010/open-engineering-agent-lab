"""Explicit opt-in common workbench route; no original FEM files needed."""

import copy
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from oeal.paper_experiments import catalog
from tools.workbench import paper_mai_mixed_holonomy_evidence as evidence
from tools.workbench.paper_experiments import main, render_catalog

MARKER = 'data-local-evidence="mai-mixed-holonomy"'


class MaiMixedRoute(unittest.TestCase):
    def test_default_and_route_order(self):
        document = catalog(doi=evidence.DOI)
        canonical = document["entries"][0]
        with patch.object(evidence, "load_mai_mixed_holonomy_projection") as load:
            page = render_catalog(document)
            load.assert_not_called()
            self.assertNotIn(MARKER, page)
        joined = copy.deepcopy(document)
        joined["queue_sha256"] = "1" * 64
        joined["entries"][0].update(queue_match="matched", queue_metadata={
            "doi": evidence.DOI, "title": "Metadata only", "year": 2023,
            "evidence_level": "metadata_only",
        })
        with (
            patch.object(evidence, "load_mai_mixed_holonomy_projection") as load,
            patch.object(evidence, "render_local_mai_mixed_holonomy") as render,
        ):
            load.return_value = object()
            render.return_value = f'<section {MARKER}>ROUTE FIXTURE ONLY</section>'
            result = render_catalog(joined, mai_mixed_holonomy_evidence=("a", "b", "c"))
            load.assert_called_once_with("a", "b", "c", canonical)
            render.assert_called_once_with(load.return_value)
            self.assertEqual(result.count(MARKER), 1)
            self.assertIn("Metadata only", result)
        self.assertEqual(render_catalog(document), page)

    def test_partial_and_wrong_identity(self):
        document = catalog(doi=evidence.DOI)
        for option in ((), ("a",), ("a", "b"), ("a", "b", None), ("a", "b", "")):
            with self.assertRaisesRegex(ValueError, "requires result"):
                render_catalog(document, mai_mixed_holonomy_evidence=option)
        with (
            patch.object(evidence, "render_local_mai_mixed_holonomy") as render,
            self.assertRaisesRegex(ValueError, "reviewed Mai result required"),
        ):
            render_catalog(document, mai_mixed_holonomy_evidence=("a", "0" * 64, "c"))
        render.assert_not_called()
        other = next(row["doi"] for row in catalog()["entries"] if row["doi"] != evidence.DOI)
        with self.assertRaisesRegex(ValueError, "canonical paper"):
            render_catalog(catalog(doi=other), mai_mixed_holonomy_evidence=("a", "b", "c"))

    def test_cli_rejects_without_output(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "catalog.json"
            source.write_text(json.dumps(catalog(doi=evidence.DOI)), encoding="utf-8")
            out = root / "page.html"
            args = ["--catalog", str(source), "--output", str(out)]
            with self.assertRaises(SystemExit):
                main([*args, "--local-mai-mixed-holonomy", "partial"])
            self.assertFalse(out.exists())
            with self.assertRaisesRegex(ValueError, "reviewed Mai result required"):
                main([*args, "--local-mai-mixed-holonomy", "missing", "0" * 64, "missing"])
            self.assertFalse(out.exists())
            with self.assertRaisesRegex(ValueError, "exact unlinked Mai result required"):
                main([*args, "--local-mai-mixed-holonomy", "missing",
                      evidence.RESULT_SHA, "missing"])
            self.assertFalse(out.exists())
            self.assertEqual(main(args), 0)
            self.assertNotIn(MARKER, out.read_text(encoding="utf-8"))

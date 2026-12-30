"""Exact receipt-bound native FCS view; full existing fixture is opt-in."""

import copy
import json
import os
import shutil
import tempfile
import unittest
from pathlib import Path

from test_paper_lc_evidence import PanelParser, temporary_bytes

from oeal.paper_experiments import catalog
from tools.workbench.paper_experiments import _catalog_anchor, main, render_catalog
from tools.workbench.paper_fcs_evidence import (
    DOI,
    _json_bytes,
    _parse_trace,
    case_ids,
    load_fcs_projection,
)


class FCSOptionTests(unittest.TestCase):
    def test_case_identifiers_and_duplicate_json(self):
        self.assertEqual(len(case_ids()), len(set(case_ids())))
        self.assertEqual(len(case_ids()), 36)
        self.assertIn("Llow/ACSMDO", case_ids())
        with self.assertRaisesRegex(ValueError, "duplicate"):
            _json_bytes(b'{"case":1,"case":2}\n')

    def test_cli_rejects_incomplete_options(self):
        with tempfile.TemporaryDirectory() as tmp:
            c, out = Path(tmp) / "catalog.json", Path(tmp) / "out.html"
            c.write_text(json.dumps(catalog(doi=DOI)))
            with self.assertRaises(SystemExit):
                main(["--catalog", str(c), "--output", str(out), "--fcs-case", "nominal/ACSMDO"])
            self.assertFalse(out.exists())


@unittest.skipUnless(os.getenv("OEAL_FCS_EVIDENCE_TEST_ROOT"), "real full FCS fixture not supplied")
class FCSArtifactTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.tmp.cleanup)
        cls.root = Path(cls.tmp.name).resolve() / "fcs"
        shutil.copytree(Path(os.environ["OEAL_FCS_EVIDENCE_TEST_ROOT"]), cls.root)
        cls.sha = os.environ["OEAL_FCS_EVIDENCE_TEST_SHA256"]
        cls.doc = catalog(doi=DOI)
        cls.row = cls.doc["entries"][0]

    def load(self, case="Llow/ACSMDO", sha=None):
        return load_fcs_projection(self.root, sha or self.sha, case, self.row)

    def test_actual_native_case_and_negative_results(self):
        p = self.load()
        self.assertEqual(p["count"], 900)
        self.assertEqual(
            p["trace_sha"], "9679eeb980b0d59d2736bf4abd5ba1177a64f427cf5782fa4f5d9c3ab6c67577"
        )
        self.assertEqual((p["improves"], p["worsens"]), (2, 6))
        self.assertAlmostEqual(p["rmse"], 3.896486034448186)
        self.assertEqual(p["actual_parameters"]["L_h"], 0.00042)
        self.assertNotEqual(self.load("Llow/conventional")["rmse"], p["rmse"])

    def test_canonical_panel_privacy_and_no_promotion(self):
        doc = copy.deepcopy(self.doc)
        args = dict(fcs_evidence=(self.root, self.sha, "Llow/ACSMDO"))
        page = render_catalog(doc, **args)
        self.assertEqual(page, render_catalog(doc, **args))
        self.assertEqual(doc, self.doc)
        self.assertEqual(page.count("not_evaluated_by_catalog"), 4)
        self.assertEqual(page.count("not_loaded_or_verified"), 1)
        self.assertEqual(page.count("<polyline"), 2)
        self.assertNotIn(str(self.root), page)
        self.assertNotIn("case,mode,k,id,iq", page)
        parser = PanelParser()
        parser.feed(page)
        self.assertEqual(parser.panels, [_catalog_anchor(self.row)])
        self.assertFalse(parser.active)
        self.assertEqual(len(parser.ids), len(set(parser.ids)))
        self.assertNotIn("data-local-evidence=", render_catalog(doc))

    def test_tamper_and_wrong_case(self):
        with self.assertRaisesRegex(ValueError, "unknown FCS"):
            self.load("../nominal/ACSMDO")
        with self.assertRaisesRegex(ValueError, "receipt identity"):
            self.load(sha="0" * 64)
        with self.assertRaisesRegex(ValueError, "canonical paper"):
            render_catalog(
                catalog(doi="10.3390/en18112894"), fcs_evidence=(self.root, self.sha, "Llow/ACSMDO")
            )
        for filename in ("receipt.json", "result.json", "trace.csv"):
            path = self.root / filename
            with temporary_bytes(path, path.read_bytes() + b"\n"), self.assertRaises(ValueError):
                self.load()

    def test_wrong_trace_epoch_rejected_even_with_shape_intact(self):
        result = json.loads((self.root / "result.json").read_text())
        summaries = {(row["case"], row["mode"]): row for row in result["cases"]}
        raw = (self.root / "trace.csv").read_bytes()
        edited = raw.replace(b"nominal,conventional,0,", b"nominal,conventional,1,", 1)
        with self.assertRaisesRegex(ValueError, "case or epoch"):
            _parse_trace(edited, ("nominal", "conventional"), summaries)

"""Real static source-bound port fixture and selected-file rejection."""

import copy
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path

from test_paper_lc_evidence import PanelParser, temporary_bytes

from experiments.boschetti_scara.__main__ import produce
from oeal.paper_experiments import catalog
from tools.workbench.paper_experiments import _catalog_anchor, main, render_catalog
from tools.workbench.paper_scara_evidence import DOI, load_scara_projection


class LocalSCARAEvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.tmp.cleanup)
        cls.root = Path(cls.tmp.name).resolve() / "scara"
        with redirect_stdout(StringIO()):
            produce(cls.root)
        cls.ledger = json.loads((cls.root / "evidence.json").read_text())["ledger_object_sha256"]
        cls.doc = catalog(doi=DOI)
        cls.row = cls.doc["entries"][0]

    def test_both_real_static_conventions_and_failure_preserved(self):
        reciprocal = load_scara_projection(self.root, self.ledger, "reciprocal", self.row)
        printed = load_scara_projection(self.root, self.ledger, "printed", self.row)
        self.assertEqual(reciprocal["count"], 9)
        self.assertLess(reciprocal["max_t4_error"], 5e-14)
        self.assertTrue(reciprocal["gravity_match"])
        self.assertFalse(printed["gravity_match"])
        self.assertGreater(reciprocal["placement_max"], 0)
        self.assertGreater(printed["missing_cross"], 0)

    def test_deterministic_canonical_private_projection(self):
        doc = copy.deepcopy(self.doc)
        args = dict(scara_evidence=(self.root, self.ledger, "printed"))
        page = render_catalog(doc, **args)
        self.assertEqual(page, render_catalog(doc, **args))
        self.assertEqual(doc, self.doc)
        self.assertEqual(page.count("not_evaluated_by_catalog"), 4)
        self.assertEqual(page.count("not_loaded_or_verified"), 1)
        self.assertIn("False", page)
        self.assertEqual(page.count("<circle"), 18)
        self.assertNotIn("<polyline", page)
        self.assertNotIn(str(self.root), page)
        self.assertNotIn("down_m_s,spin_rad_s", page)
        self.assertNotIn("source.json", page)
        parser = PanelParser()
        parser.feed(page)
        self.assertEqual(parser.panels, [_catalog_anchor(self.row)])
        self.assertEqual(len(parser.ids), len(set(parser.ids)))
        self.assertFalse(parser.active)
        self.assertNotIn("data-local-evidence=", render_catalog(doc))

    def test_wrong_case_and_selected_files(self):
        with self.assertRaisesRegex(ValueError, "unknown SCARA"):
            load_scara_projection(self.root, self.ledger, "../printed", self.row)
        with self.assertRaisesRegex(ValueError, "ledger identity"):
            load_scara_projection(self.root, "0" * 64, "printed", self.row)
        with self.assertRaisesRegex(ValueError, "canonical paper"):
            render_catalog(
                catalog(doi="10.3390/en18112894"),
                scara_evidence=(self.root, self.ledger, "printed"),
            )
        p = self.root / "printed/run/receipt.json"
        with temporary_bytes(p, (self.root / "reciprocal/run/receipt.json").read_bytes()):
            with self.assertRaisesRegex(ValueError, "run receipt"):
                load_scara_projection(self.root, self.ledger, "printed", self.row)
        for relative in (
            "printed/run/trace.csv",
            "printed/independent.csv",
            "streams/placement.csv",
            "ledger/" + self.ledger + ".json",
        ):
            p = self.root / relative
            with temporary_bytes(p, p.read_bytes() + b"\n"), self.assertRaises(ValueError):
                load_scara_projection(self.root, self.ledger, "printed", self.row)

    def test_model_and_duplicate_view_rejected(self):
        for filename, mutate in (
            ("printed/model.json", lambda d: d.update(scientific_acceptance="accepted")),
            ("printed/sequence.json", lambda d: d["inputs"].reverse()),
            ("view.json", lambda d: d["nodes"].append(d["nodes"][0])),
        ):
            p = self.root / filename
            d = json.loads(p.read_text())
            mutate(d)
            with temporary_bytes(p, json.dumps(d).encode()), self.assertRaises(ValueError):
                load_scara_projection(self.root, self.ledger, "printed", self.row)

    def test_cli_requires_all_three_inputs_and_never_overwrites(self):
        c = Path(self.tmp.name) / "catalog.json"
        c.write_text(json.dumps(self.doc))
        out = Path(self.tmp.name) / "local.html"
        args = ["--catalog", str(c), "--output", str(out), "--scara-evidence", str(self.root)]
        with self.assertRaises(SystemExit):
            main(args)
        self.assertFalse(out.exists())
        args += ["--scara-ledger-sha256", self.ledger, "--scara-case", "printed"]
        self.assertEqual(main(args), 0)
        original = out.read_bytes()
        with self.assertRaises(FileExistsError):
            main(args)
        self.assertEqual(out.read_bytes(), original)

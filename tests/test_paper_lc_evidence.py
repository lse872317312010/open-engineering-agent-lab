"""Selected LC evidence binding: real native subset, tampering and no promotion."""

import copy
import json
import os
import tempfile
import unittest
from contextlib import contextmanager, redirect_stdout
from html.parser import HTMLParser
from importlib.util import find_spec
from io import StringIO
from pathlib import Path

from benchmarks import li_lc_adrc, li_lc_native
from benchmarks import paper_replay_evidence as ev
from oeal.models import lc_spmsm
from oeal.paper_experiments import catalog
from tools.workbench.paper_experiments import _catalog_anchor, main, render_catalog
from tools.workbench.paper_lc_evidence import DOI, load_lc_projection


@contextmanager
def temporary_bytes(path, replacement):
    original = path.read_bytes()
    try:
        path.write_bytes(replacement)
        yield
    finally:
        path.write_bytes(original)


class PanelParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.article = None
        self.panels = []
        self.active = []
        self.ids = []

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "article":
            self.article = attrs["id"]
        if "id" in attrs:
            self.ids.append(attrs["id"])
        if attrs.get("data-local-evidence") == "selected-artifact-binding":
            self.panels.append(self.article)
        if tag in {"script", "iframe", "object", "embed", "form", "image"} or any(
            k.startswith("on") or k in {"src", "srcdoc", "action"} for k in attrs
        ):
            self.active.append(tag)

    def handle_endtag(self, tag):
        if tag == "article":
            self.article = None


@unittest.skipUnless(find_spec("scipy") is not None, "LC native fixture needs optional SciPy")
class LocalLCEvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # A bounded, actual two-case native test fixture, not the full published benchmark.
        # The full executable output is tested separately when operator supplied.
        cls.tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.tmp.cleanup)
        cls.root = Path(cls.tmp.name).resolve() / "fixture"
        cls.root.mkdir()
        src = li_lc_adrc.source()
        streams, inputs, rates, runs = {}, [], [], {}
        with redirect_stdout(StringIO()):
            for name in ("table_zp", "wrong_sensor"):
                runs[name] = li_lc_native.run_case(
                    cls.root, src, name, li_lc_native.cases()[name], streams, inputs, rates
                )
            ev.publish(
                cls.root,
                li_lc_native.__file__,
                DOI,
                runs,
                streams,
                {
                    "plant_sha256": ev.digest(lc_spmsm.__file__),
                    "controller_sha256": ev.digest(li_lc_adrc.__file__),
                    "test_subset": True,
                },
                ["Two actual native cases in test fixture; no original experiment."],
                {"component_fixture": True},
            )
        cls.ledger = json.loads((cls.root / "evidence.json").read_text())["ledger_object_sha256"]
        cls.doc = catalog(doi=DOI)
        cls.row = cls.doc["entries"][0]

    def test_selected_case_render_preserves_baseline_gates(self):
        d = copy.deepcopy(self.doc)
        p = load_lc_projection(self.root, self.ledger, "table_zp", self.row)
        self.assertEqual(p["count"], 240)
        self.assertAlmostEqual(p["final_q_end"], 5.0, places=8)
        first = render_catalog(d, lc_evidence=(self.root, self.ledger, "table_zp"))
        self.assertEqual(first, render_catalog(d, lc_evidence=(self.root, self.ledger, "table_zp")))
        self.assertEqual(self.doc, d)
        self.assertEqual(first.count("not_evaluated_by_catalog"), 4)
        self.assertEqual(first.count("not_loaded_or_verified"), 1)
        self.assertNotIn(str(self.root), first)
        self.assertNotIn("time_s,omega_rad_s,angle_rad", first)
        self.assertNotIn("source.json", first)
        self.assertIn("<polyline", first)
        parser = PanelParser()
        parser.feed(first)
        self.assertEqual(parser.panels, [_catalog_anchor(self.row)])
        self.assertEqual(len(parser.ids), len(set(parser.ids)))
        self.assertFalse(parser.active)
        self.assertNotIn("data-local-evidence=", render_catalog(d))

    def test_failure_case_retained_and_wrong_case_rejected(self):
        p = load_lc_projection(self.root, self.ledger, "wrong_sensor", self.row)
        self.assertNotEqual(p["status"], "complete")
        with self.assertRaisesRegex(ValueError, "unknown LC case"):
            load_lc_projection(self.root, self.ledger, "ports", self.row)
        with self.assertRaisesRegex(ValueError, "unknown LC case"):
            load_lc_projection(self.root, self.ledger, "../table_zp", self.row)
        with self.assertRaisesRegex(ValueError, "canonical paper"):
            render_catalog(
                catalog(doi="10.3390/en19215286"), lc_evidence=(self.root, self.ledger, "table_zp")
            )
        wrong = self.root / "wrong_sensor" / "run" / "receipt.json"
        target = self.root / "table_zp" / "run" / "receipt.json"
        with (
            temporary_bytes(target, wrong.read_bytes()),
            self.assertRaisesRegex(ValueError, "run receipt differs"),
        ):
            load_lc_projection(self.root, self.ledger, "table_zp", self.row)

    def test_wrong_digest_and_tampered_ledger_or_trace(self):
        with self.assertRaisesRegex(ValueError, "ledger identity differs"):
            load_lc_projection(self.root, "0" * 64, "table_zp", self.row)
        for relative in (
            "streams/table_zp.csv",
            "table_zp/run/trace.csv",
            "table_zp/independent.csv",
            "ledger/" + self.ledger + ".json",
        ):
            path = self.root / relative
            with temporary_bytes(path, path.read_bytes() + b"\n"), self.assertRaises(ValueError):
                load_lc_projection(self.root, self.ledger, "table_zp", self.row)
        # Different model / input hashes cannot be hidden by changing JSON whitespace.
        path = self.root / "table_zp" / "model.json"
        model = json.loads(path.read_text())
        model["scientific_acceptance"] = "accepted"
        with temporary_bytes(path, json.dumps(model).encode()), self.assertRaises(ValueError):
            load_lc_projection(self.root, self.ledger, "table_zp", self.row)
        path = self.root / "table_zp" / "sequence.json"
        sequence = json.loads(path.read_text())
        sequence["inputs"][0]["refq"] = 99
        with (
            temporary_bytes(path, json.dumps(sequence).encode()),
            self.assertRaisesRegex(ValueError, "input hash differs"),
        ):
            load_lc_projection(self.root, self.ledger, "table_zp", self.row)

    def test_unbound_view_and_duplicate_nodes_rejected(self):
        path = self.root / "view.json"
        view = json.loads(path.read_text())
        duplicate = copy.deepcopy(view)
        duplicate["nodes"].append(duplicate["nodes"][0])
        with (
            temporary_bytes(path, json.dumps(duplicate).encode()),
            self.assertRaisesRegex(ValueError, "duplicate or invalid view identity"),
        ):
            load_lc_projection(self.root, self.ledger, "table_zp", self.row)
        view["nodes"][0]["label"] = "invented topology"
        with (
            temporary_bytes(path, json.dumps(view).encode()),
            self.assertRaisesRegex(ValueError, "view graph differs"),
        ):
            load_lc_projection(self.root, self.ledger, "table_zp", self.row)

    def test_cli_all_arguments_and_no_output_on_failure(self):
        root = Path(self.tmp.name).resolve()
        source, output = root / "catalog.json", root / "view.html"
        source.write_text(json.dumps(self.doc))
        args = ["--catalog", str(source), "--output", str(output)]
        with self.assertRaises(SystemExit):
            main(args + ["--lc-evidence", str(self.root)])
        self.assertFalse(output.exists())
        with self.assertRaises(ValueError):
            main(
                args
                + [
                    "--lc-evidence",
                    str(self.root),
                    "--lc-ledger-sha256",
                    "0" * 64,
                    "--lc-case",
                    "table_zp",
                ]
            )
        self.assertFalse(output.exists())
        self.assertEqual(
            main(
                args
                + [
                    "--lc-evidence",
                    str(self.root),
                    "--lc-ledger-sha256",
                    self.ledger,
                    "--lc-case",
                    "table_zp",
                ]
            ),
            0,
        )
        self.assertIn("data-local-evidence=", output.read_text())


class SuppliedFullLCOutputTests(unittest.TestCase):
    @unittest.skipUnless(
        os.getenv("OEAL_LC_EVIDENCE_TEST_ROOT"), "optional actual full local LC output not supplied"
    )
    def test_full_existing_output(self):
        root = Path(os.environ["OEAL_LC_EVIDENCE_TEST_ROOT"])
        ledger_sha = os.environ["OEAL_LC_EVIDENCE_TEST_SHA256"]
        page = render_catalog(
            catalog(), include_historical=True, lc_evidence=(root, ledger_sha, "table_zp")
        )
        self.assertEqual(page.count("data-local-evidence="), 1)
        self.assertNotIn(str(root), page)


if __name__ == "__main__":
    unittest.main()

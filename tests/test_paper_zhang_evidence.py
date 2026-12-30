"""Native Zhang existing exact receipt and generated model panel tests."""

import copy
import json
import os
import shutil
import tempfile
import unittest
from pathlib import Path

from test_paper_lc_evidence import PanelParser, temporary_bytes

from benchmarks import frontier_zhang_flywheel as z
from oeal.paper_experiments import catalog
from tools.workbench.paper_experiments import _catalog_anchor, main, render_catalog
from tools.workbench.paper_zhang_evidence import CASES, DOI, _json, load_zhang_projection


class ZhangOptionTests(unittest.TestCase):
    def test_case_inventory_and_duplicate_json(self):
        self.assertEqual(len(CASES), len(set(CASES)))
        self.assertEqual(len(CASES), 12)
        with self.assertRaisesRegex(ValueError, "duplicate"):
            _json(b'{"x":1,"x":2}')

    def test_incomplete_cli(self):
        with tempfile.TemporaryDirectory() as tmp:
            c, out = Path(tmp) / "catalog.json", Path(tmp) / "out.html"
            c.write_text(json.dumps(catalog(doi=DOI)))
            with self.assertRaises(SystemExit):
                main(
                    [
                        "--catalog",
                        str(c),
                        "--output",
                        str(out),
                        "--zhang-case",
                        "12000-1000-1.0-oracle",
                    ]
                )
            self.assertFalse(out.exists())


@unittest.skipUnless(
    os.getenv("OEAL_ZHANG_EVIDENCE_TEST_ROOT"), "existing real Zhang fixture not supplied"
)
class ZhangArtifactTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.tmp.cleanup)
        cls.root = Path(cls.tmp.name).resolve() / "zhang"
        shutil.copytree(os.environ["OEAL_ZHANG_EVIDENCE_TEST_ROOT"], cls.root)
        cls.digest = os.environ["OEAL_ZHANG_EVIDENCE_TEST_SHA256"]
        cls.doc = catalog(doi=DOI)
        cls.row = cls.doc["entries"][0]

    def load(self, case="12000-1000-1.0-oracle", digest=None):
        return load_zhang_projection(self.root, digest or self.digest, case, self.row)

    def test_actual_conditional_failure_and_compiled_model(self):
        p = self.load()
        self.assertEqual(p["count"], 1000)
        self.assertEqual(p["item"]["clip_count"], 4)
        self.assertAlmostEqual(p["item"]["nominal_eq25_diff_a"], 0.9774951908342477)
        self.assertEqual(p["desc"]["period_s"], 0.0002)
        self.assertEqual(len(p["desc"]["equations"]), 4)
        self.assertEqual(self.load("12000-500-1.0-oracle")["item"]["clip_count"], 0)
        self.assertGreater(self.load("12000-500-1.0-no_delay")["item"]["nominal_eq25_diff_a"], 4)

    def test_private_canonical_panel_no_gate_promotion(self):
        d = copy.deepcopy(self.doc)
        args = dict(zhang_evidence=(self.root, self.digest, "12000-1000-1.0-oracle"))
        p = render_catalog(d, **args)
        self.assertEqual(p, render_catalog(d, **args))
        self.assertEqual(self.doc, d)
        base = render_catalog(d)
        self.assertEqual(
            p.count("not_evaluated_by_catalog"), base.count("not_evaluated_by_catalog")
        )
        self.assertEqual(p.count("not_loaded_or_verified"), base.count("not_loaded_or_verified"))
        self.assertEqual(p.count("<polyline"), 3)
        self.assertNotIn(str(self.root), p)
        self.assertNotIn("case,tick,time_s", p)
        parser = PanelParser()
        parser.feed(p)
        self.assertEqual(parser.panels, [_catalog_anchor(self.row)])
        self.assertEqual(len(parser.ids), len(set(parser.ids)))
        self.assertFalse(parser.active)

    def test_wrong_receipt_case_and_tamper(self):
        with self.assertRaisesRegex(ValueError, "receipt identity"):
            self.load(digest="0" * 64)
        with self.assertRaisesRegex(ValueError, "unknown Zhang"):
            self.load("../12000-1000-1.0-oracle")
        with self.assertRaisesRegex(ValueError, "canonical paper"):
            render_catalog(
                catalog(doi="10.3390/en18112894"),
                zhang_evidence=(self.root, self.digest, "12000-1000-1.0-oracle"),
            )
        for name in ("trace.csv", "result.json", "12000-1000-1.0-oracle.generated.json"):
            path = self.root / name
            with temporary_bytes(path, path.read_bytes() + b"\n"), self.assertRaises(ValueError):
                self.load()

    def _resealed_reject(self, name, changed, reason):
        receipt_path = self.root / "receipt.json"
        receipt = json.loads(receipt_path.read_bytes())
        receipt["artifacts"][name] = dict(bytes=len(changed), sha256=z.sha(changed))
        raw = z.jbytes(receipt)
        with temporary_bytes(self.root / name, changed), temporary_bytes(receipt_path, raw):
            with self.assertRaisesRegex(ValueError, reason):
                self.load(digest=z.sha(raw))

    def test_wrong_source_and_wrong_case_model_even_if_resealed(self):
        result = json.loads((self.root / "result.json").read_bytes())
        result["source_pdf_sha256"] = "0" * 64
        self._resealed_reject("result.json", z.jbytes(result), "source/run/scope")
        alternate = (self.root / "12000-500-0.8-oracle.generated.json").read_bytes()
        self._resealed_reject(
            "12000-1000-1.0-oracle.generated.json", alternate, "compiled model differs"
        )

    def test_wrong_trace_alias_nan_clock_even_if_resealed(self):
        raw = (self.root / "trace.csv").read_bytes()
        self._resealed_reject(
            "trace.csv",
            raw.replace(b"6000-500-1.0-oracle,0,", b"6000-1000-1.0-oracle,0,", 1),
            "case or epoch",
        )
        self._resealed_reject(
            "trace.csv",
            raw.replace(b"6000-500-1.0-oracle,0,0.0,", b"6000-500-1.0-oracle,0,nan,", 1),
            "nonfinite",
        )
        self._resealed_reject(
            "trace.csv",
            raw.replace(b"6000-500-1.0-oracle,0,0.0,", b"6000-500-1.0-oracle,0,0.0002,", 1),
            "clock",
        )

"""Actual trusted aggregate report projection with strict scope/geometry."""

import json
import os
import tempfile
import unittest
from pathlib import Path

from test_paper_lc_evidence import PanelParser, temporary_bytes

from oeal.paper_experiments import catalog
from tools.workbench.paper_liu_evidence import (
    DOI,
    REFS,
    _json,
    load_liu_projection,
    render_local_liu,
)


class LiuEvidenceUnitTests(unittest.TestCase):
    def test_reference_roster_and_duplicate_json(self):
        self.assertEqual(len(REFS), 5)
        self.assertEqual(REFS["0.66"], [0.66, 0.0])
        with self.assertRaisesRegex(ValueError, "duplicate"):
            _json(b'{"case":1,"case":2}')


@unittest.skipUnless(
    os.getenv("OEAL_LIU_EVIDENCE_TEST_RESULT"), "real Liu aggregate result required"
)
class LiuEvidenceActualTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.tmp.cleanup)
        cls.path = Path(cls.tmp.name).resolve() / "report.json"
        cls.path.write_bytes(Path(os.environ["OEAL_LIU_EVIDENCE_TEST_RESULT"]).read_bytes())
        cls.sha = os.environ["OEAL_LIU_EVIDENCE_TEST_SHA256"]
        cls.row = catalog(doi=DOI)["entries"][0]

    def load(self, case="0.66", sha=None):
        return load_liu_projection(self.path, sha or self.sha, case, self.row)

    def test_actual_failure_geometry_and_completed_case(self):
        p = self.load()
        self.assertEqual(p["runs"][0]["cycles"], 1)
        self.assertEqual(p["runs"][1]["stopped"], "second compensation outside hexagon")
        self.assertAlmostEqual(p["second"][0], 0.6995213548685035)
        self.assertAlmostEqual(p["second"][1], -0.08)
        self.assertAlmostEqual(p["native"]["max_mixed_epoch_error_A"], 0.10233943424085394)
        good = self.load("0.05")
        self.assertEqual(good["runs"][1]["cycles"], 20)
        self.assertEqual(good["runs"][1]["racs_completed_pairs"], 10)
        self.assertEqual(good["runs"][1]["samples"], 20)
        self.assertIsNone(good["runs"][1]["stopped"])

    def test_deterministic_private_geometry_not_trace(self):
        p = render_local_liu(self.load())
        self.assertEqual(p, render_local_liu(self.load()))
        self.assertEqual(p.count("<polygon"), 7)
        self.assertEqual(p.count("<polyline"), 0)
        self.assertNotIn(str(self.path), p)
        self.assertIn("不存在独立运行凭证", p)
        self.assertIn("second compensation outside hexagon", p)
        self.assertIn("没有重新执行原生仿真", p)
        parser = PanelParser()
        parser.feed('<article id="liu">' + p + "</article>")
        self.assertEqual(parser.panels, ["liu"])
        self.assertFalse(parser.active)

    def test_wrong_result_case_and_catalog(self):
        with self.assertRaisesRegex(ValueError, "result identity"):
            self.load(sha="0" * 64)
        with self.assertRaisesRegex(ValueError, "unknown Liu"):
            self.load("../0.66")
        wrong = catalog(doi="10.3390/en18112894")["entries"][0]
        with self.assertRaisesRegex(ValueError, "catalog"):
            load_liu_projection(self.path, self.sha, "0.66", wrong)
        with temporary_bytes(self.path, self.path.read_bytes() + b"\n"):
            with self.assertRaisesRegex(ValueError, "result identity"):
                self.load()

    def _resealed(self, mutator, reason):
        import hashlib

        obj = json.loads(self.path.read_bytes())
        mutator(obj)
        raw = (json.dumps(obj, sort_keys=True, ensure_ascii=False, allow_nan=False) + "\n").encode()
        with temporary_bytes(self.path, raw), self.assertRaisesRegex(ValueError, reason):
            self.load(sha=hashlib.sha256(raw).hexdigest())

    def test_resealed_wrong_source_model_reference_and_adc_count(self):
        self._resealed(
            lambda r: r["source_figures"].update(publisher_pdf_sha256="0" * 64),
            "publisher source identity",
        )
        self._resealed(
            lambda r: r["native"].update(compiler_spec_sha256="0" * 64), "compiler description"
        )
        self._resealed(
            lambda r: r["native"]["runs"][-1].update(ref_pu=[0.05, 0.0]), "mode/reference"
        )
        self._resealed(lambda r: r["native"]["runs"][-1].update(samples=4), "ADC-count")
        self._resealed(
            lambda r: r["native"]["runs"][-1].update(racs_second_vector_pu=[0.66, 0.0]),
            "second-vector",
        )
        self._resealed(
            lambda r: r["source_figures"]["plotted_error_envelopes"][0].update(printed_RMS_A=0.0),
            "published numerical identity",
        )

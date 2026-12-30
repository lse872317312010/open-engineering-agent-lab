"""Actual receipt-bound Kang static evidence and negative identity tests."""

import json
import os
import shutil
import tempfile
import unittest
from pathlib import Path

from test_paper_lc_evidence import PanelParser, temporary_bytes

from benchmarks import frontier_kang_svs as k
from tools.workbench.paper_kang_evidence import (
    CASES,
    DOI,
    ENTRY,
    _json,
    load_kang_projection,
    render_local_kang,
)


def catalog_row():
    # Root integrates the new manifest separately; this is exactly the identity
    # fields consumed by the standalone projection, bound to actual code bytes.
    return dict(
        doi=DOI,
        intake_cohort="frontier_dec30",
        input_policy="operator_local",
        entrypoint=dict(path=ENTRY, sha256=k.sha(Path(k.__file__).read_bytes())),
    )


class KangEvidenceUnitTests(unittest.TestCase):
    def test_case_roster_and_duplicate_json(self):
        self.assertEqual(len(CASES), 9)
        self.assertIn("B-750", CASES)
        with self.assertRaisesRegex(ValueError, "duplicate"):
            _json(b'{"case":1,"case":2}')


@unittest.skipUnless(
    os.getenv("OEAL_KANG_EVIDENCE_TEST_ROOT"), "real Kang receipt fixture required"
)
class KangEvidenceActualTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.tmp.cleanup)
        cls.root = Path(cls.tmp.name).resolve() / "kang"
        shutil.copytree(os.environ["OEAL_KANG_EVIDENCE_TEST_ROOT"], cls.root)
        cls.sha = os.environ["OEAL_KANG_EVIDENCE_TEST_SHA256"]
        cls.row = catalog_row()

    def load(self, case="B-750", digest=None):
        return load_kang_projection(self.root, digest or self.sha, case, self.row)

    def test_actual_static_model_and_constraint_plot(self):
        first = self.load()
        self.assertEqual(len(first["points"]), 122)
        self.assertFalse(first["desc"]["states"])
        self.assertEqual(first["desc"]["period_s"], 0.0001)
        # Real B-750 case includes a raw SVS point that violates voltage,
        # followed by an actually recorded feasible projected point.
        self.assertTrue(
            any(
                r["raw_voltage"] > first["vm"] and r["projected"]
                for r in first["points"]
                if not r["speed_only"]
            )
        )
        self.assertTrue(all(r["issued_voltage"] <= first["vm"] + 1e-8 for r in first["points"]))
        page = render_local_kang(first)
        self.assertEqual(page, render_local_kang(self.load()))
        self.assertEqual(page.count("<polyline"), 5)
        self.assertIn("32/54", page)
        self.assertNotIn(str(self.root), page)
        self.assertNotIn("model,w,torque", page)
        parser = PanelParser()
        parser.feed('<article id="test">' + page + "</article>")
        self.assertEqual(parser.panels, ["test"])
        self.assertFalse(parser.active)
        self.assertIn("不表示物理采样时钟", page)

    def test_wrong_receipt_case_catalog_and_tamper(self):
        with self.assertRaisesRegex(ValueError, "receipt identity"):
            self.load(digest="0" * 64)
        with self.assertRaisesRegex(ValueError, "unknown Kang"):
            self.load("../B-750")
        invalid = catalog_row()
        invalid["doi"] = "10.3390/en18112894"
        with self.assertRaisesRegex(ValueError, "catalog"):
            load_kang_projection(self.root, self.sha, "B-750", invalid)
        for name in ("trace.csv", "A.generated.json", "result.json"):
            p = self.root / name
            with temporary_bytes(p, p.read_bytes() + b"\n"), self.assertRaises(ValueError):
                self.load()

    def _resealed(self, name, data, reason):
        receipt_file = self.root / "receipt.json"
        receipt = json.loads(receipt_file.read_bytes())
        receipt["artifacts"][name] = dict(bytes=len(data), sha256=k.sha(data))
        raw = k.jbytes(receipt)
        with temporary_bytes(self.root / name, data), temporary_bytes(receipt_file, raw):
            with self.assertRaisesRegex(ValueError, reason):
                self.load(digest=k.sha(raw))

    def test_resealed_wrong_source_compiled_identity(self):
        result = json.loads((self.root / "result.json").read_bytes())
        result["source_pdf_sha256"] = "0" * 64
        self._resealed("result.json", k.jbytes(result), "source/run/scope")
        self._resealed(
            "A.generated.json",
            (self.root / "B.generated.json").read_bytes(),
            "generated model differs",
        )

    def test_resealed_trace_alias_nan_clock_and_torque(self):
        trace = (self.root / "trace.csv").read_bytes()
        self._resealed("trace.csv", trace.replace(b"A,120,", b"B,120,", 1), "case/method")
        self._resealed("trace.csv", trace.replace(b"0.09971123638405864", b"nan", 1), "nonfinite")
        self._resealed(
            "trace.csv",
            trace.replace(b"model,w,torque,", b"model,w,time_s,", 1),
            "static trace columns",
        )
        self._resealed("trace.csv", trace.replace(b"0.09971123638405864", b"0.1", 1), "torque grid")

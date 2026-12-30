import os
import tempfile
import unittest
from pathlib import Path

from oeal.paper_experiments import load_manifest
from tools.workbench.paper_st_mfcc_adaptation_source_evidence import (
    DOI,
    RESULT_SHA,
    load_st_mfcc_adaptation_projection,
    render_local_st_mfcc_adaptation,
)

PDF = os.getenv("OEAL_ST_MFCC_PDF")
RESULT = os.getenv("OEAL_ST_MFCC_RESULT")


def row():
    return next(r for r in load_manifest()["entries"] if r["doi"] == DOI)


class PanelTests(unittest.TestCase):
    def test_wrong_identity(self):
        with self.assertRaises(ValueError):
            load_st_mfcc_adaptation_projection("a", "b", "c", {})

    def test_mutated_metadata_rejected(self):
        for field in ("label", "source_url", "scope"):
            r = row()
            r[field] = "mutated"
            with self.subTest(field=field), self.assertRaisesRegex(
                ValueError, "canonical ST-MFCC identity differs"
            ):
                load_st_mfcc_adaptation_projection("a", RESULT_SHA, "c", r)

    @unittest.skipUnless(PDF and RESULT, "exact local fixtures required")
    def test_actual(self):
        p = load_st_mfcc_adaptation_projection(RESULT, RESULT_SHA, PDF, row())
        self.assertEqual(len(p["native"]["rows"]), 10)
        h = render_local_st_mfcc_adaptation(p)
        for s in (
            "145",
            "14.4ms",
            "1.5ms",
            "110.129284",
            "0.367098",
            "0.099116",
            "&gt;15",
            "未重构图",
            "8个",
        ):
            self.assertIn(s, h)
        for s in (PDF, RESULT, "<img", "<script", "file://"):
            self.assertNotIn(s, h)

    @unittest.skipUnless(PDF and RESULT, "exact local fixtures required")
    def test_tamper_private_copy(self):
        raw = Path(RESULT).read_bytes()
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "bad.json"
            p.write_bytes(raw.replace(b'"full_acceptance": false', b'"full_acceptance": true '))
            with self.assertRaises(ValueError):
                load_st_mfcc_adaptation_projection(p, RESULT_SHA, PDF, row())
        self.assertEqual(Path(RESULT).read_bytes(), raw)
        r = row()
        r["entrypoint"] = {}
        with self.assertRaises(ValueError):
            load_st_mfcc_adaptation_projection(RESULT, RESULT_SHA, PDF, r)

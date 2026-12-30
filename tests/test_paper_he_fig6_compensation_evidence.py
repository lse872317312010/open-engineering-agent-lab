import os
import tempfile
import unittest
from pathlib import Path

from oeal.paper_experiments import load_manifest
from tools.workbench.paper_he_fig6_compensation_evidence import (
    DOI,
    RESULT_SHA,
    load_he_fig6_compensation_projection,
    render_local_he_fig6_compensation,
)

PDF = os.getenv("OEAL_HE_FIG6_PDF")
RESULT = os.getenv("OEAL_HE_FIG6_RESULT")


def row():
    return next(r for r in load_manifest()["entries"] if r["doi"] == DOI)


class PanelTests(unittest.TestCase):
    def test_wrong_identity(self):
        with self.assertRaises(ValueError):
            load_he_fig6_compensation_projection("a", "b", "c", {})

    @unittest.skipUnless(PDF and RESULT, "exact local fixtures required")
    def test_actual(self):
        p = load_he_fig6_compensation_projection(RESULT, RESULT_SHA, PDF, row())
        self.assertEqual(len(p["figure"]["rows"]), 16)
        h = render_local_he_fig6_compensation(p)
        for s in (
            "7.062500",
            "7.693966",
            "0.016578",
            "0.024150",
            "72次",
            "24次",
            "0.177830",
            "9.837644",
            "秩1",
        ):
            self.assertIn(s, h)
        for s in (PDF, RESULT, "<img", "<script", "file://"):
            self.assertNotIn(s, h)

    @unittest.skipUnless(PDF and RESULT, "exact local fixtures required")
    def test_tampered_private_copy(self):
        raw = Path(RESULT).read_bytes()
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / "bad.json"
            f.write_bytes(raw.replace(b'"full_acceptance": false', b'"full_acceptance": true '))
            with self.assertRaises(ValueError):
                load_he_fig6_compensation_projection(f, RESULT_SHA, PDF, row())
        self.assertEqual(Path(RESULT).read_bytes(), raw)
        r = row()
        r["entrypoint"] = {}
        with self.assertRaises(ValueError):
            load_he_fig6_compensation_projection(RESULT, RESULT_SHA, PDF, r)

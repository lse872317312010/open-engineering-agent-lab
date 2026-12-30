import os
import tempfile
import unittest
from pathlib import Path

from oeal.paper_experiments import load_manifest
from tools.workbench.paper_li_acsmdo_mismatch_completion_evidence import (
    DOI,
    RESULT_SHA,
    load_li_acsmdo_mismatch_projection,
    render_local_li_acsmdo_mismatch,
)

PDF = os.getenv("OEAL_LI_MISMATCH_PDF")
PRIOR = os.getenv("OEAL_LI_MISMATCH_PRIOR")
RESULT = os.getenv("OEAL_LI_MISMATCH_RESULT")


def row():
    return next(x for x in load_manifest()["entries"] if x["doi"] == DOI)


class PanelTests(unittest.TestCase):
    def test_wrong_identity(self):
        with self.assertRaises(ValueError):
            load_li_acsmdo_mismatch_projection("a", "b", "c", "d", {})

    @unittest.skipUnless(PDF and PRIOR and RESULT, "exact private fixtures required")
    def test_actual(self):
        p = load_li_acsmdo_mismatch_projection(RESULT, RESULT_SHA, PDF, PRIOR, row())
        self.assertEqual(len(p["rows"]), 27)
        self.assertEqual(len(p["figure"]), 72)
        h = render_local_li_acsmdo_mismatch(p)
        for value in (
            "27/27",
            "0/27",
            "12/27",
            "2.43748",
            "1.74723",
            "EV2_ISMO",
            "4.26400",
            "4/8",
            "5/8",
            "158",
        ):
            self.assertIn(value, h)
        for v in (PDF, PRIOR, RESULT, "<img", "<script", "sparse_trace"):
            self.assertNotIn(v, h)

    @unittest.skipUnless(PDF and PRIOR and RESULT, "exact private fixtures required")
    def test_tamper_private_copy(self):
        with tempfile.TemporaryDirectory() as d:
            bad = Path(d) / "bad.json"
            b = Path(RESULT).read_bytes()
            bad.write_bytes(b.replace(b'"full_acceptance": false', b'"full_acceptance": true '))
            with self.assertRaises(ValueError):
                load_li_acsmdo_mismatch_projection(bad, RESULT_SHA, PDF, PRIOR, row())
            self.assertEqual(Path(RESULT).read_bytes(), b)
        r = row()
        r["entrypoint"] = {}
        with self.assertRaises(ValueError):
            load_li_acsmdo_mismatch_projection(RESULT, RESULT_SHA, PDF, PRIOR, r)

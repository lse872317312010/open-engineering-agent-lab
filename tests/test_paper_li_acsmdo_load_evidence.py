import os
import tempfile
import unittest
from pathlib import Path

from oeal.paper_experiments import load_manifest
from tools.workbench.paper_li_acsmdo_load_evidence import (
    DOI,
    RESULT_SHA,
    load_li_acsmdo_load_projection,
    render_local_li_acsmdo_load,
)


def row():
    data = load_manifest()
    return next(x for x in data["entries"] if x["doi"] == DOI)


class TestLiLoadPanel(unittest.TestCase):
    def test_wrong_identity(self):
        with self.assertRaises(ValueError):
            load_li_acsmdo_load_projection("a", "b", "c", "bad", {})

    @unittest.skipUnless(
        os.getenv("LI_LOAD_DIR") and os.getenv("LI_ACSMDO_PDF"),
        "exact local operator fixtures unavailable",
    )
    def test_actual(self):
        d = Path(os.environ["LI_LOAD_DIR"])
        pdf = Path(os.environ["LI_ACSMDO_PDF"])
        p = load_li_acsmdo_load_projection(
            d / "final2.json", d / "final2.receipt.json", pdf, RESULT_SHA, row()
        )
        self.assertEqual(len(p["rows"]), 7)
        self.assertTrue(all("sparse_trace" not in x for x in p["rows"]))
        html = render_local_li_acsmdo_load(p)
        self.assertIn("0.7711", html)
        self.assertIn("3.3291", html)
        self.assertIn("1.7352", html)
        self.assertNotIn(str(pdf), html)
        self.assertNotIn("<img", html)

    @unittest.skipUnless(
        os.getenv("LI_LOAD_DIR") and os.getenv("LI_ACSMDO_PDF"),
        "exact local operator fixtures unavailable",
    )
    def test_tampered_receipt_or_catalog(self):
        d = Path(os.environ["LI_LOAD_DIR"])
        pdf = Path(os.environ["LI_ACSMDO_PDF"])
        with tempfile.TemporaryDirectory() as tmp:
            bad = Path(tmp) / "receipt.json"
            raw = (d / "final2.receipt.json").read_bytes()
            bad.write_bytes(raw.replace(b"entry_sha256", b"xxxxx_sha256"))
            with self.assertRaises(ValueError):
                load_li_acsmdo_load_projection(d / "final2.json", bad, pdf, RESULT_SHA, row())
            r = row()
            r["entrypoint"] = {"path": "bad", "sha256": "bad"}
            with self.assertRaises(ValueError):
                load_li_acsmdo_load_projection(
                    d / "final2.json", d / "final2.receipt.json", pdf, RESULT_SHA, r
                )

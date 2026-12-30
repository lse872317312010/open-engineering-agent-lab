import os
import tempfile
import unittest
from pathlib import Path

from oeal.paper_experiments import load_manifest
from tools.workbench.paper_lisinski_fig6_load_evidence import (
    DOI,
    RESULT,
    load_lisinski_fig6_load_projection,
    render_local_lisinski_fig6_load,
)


def row():
    return next(x for x in load_manifest()["entries"] if x["doi"] == DOI)


class TestLisińskiPanel(unittest.TestCase):
    def test_wrong_identity(self):
        with self.assertRaises(ValueError):
            load_lisinski_fig6_load_projection("a", "b", "c", "bad", {})

    @unittest.skipUnless(
        os.getenv("LISINSKI_FIG6_SOURCE") and os.getenv("LISINSKI_FIG6_RESULT"),
        "exact local fixtures unavailable",
    )
    def test_actual(self):
        d = Path(os.environ["LISINSKI_FIG6_RESULT"])
        s = Path(os.environ["LISINSKI_FIG6_SOURCE"])
        p = load_lisinski_fig6_load_projection(
            d / "final1.json", d / "final1.receipt.json", s, RESULT, row()
        )
        self.assertEqual(len(p["rows"]), 21)
        self.assertTrue(all("sparse_derived" not in r for r in p["rows"]))
        html = render_local_lisinski_fig6_load(p)
        for t in ("0/14", "3/14", "2696", "441"):
            self.assertIn(t, html)
        self.assertNotIn(str(s), html)
        self.assertNotIn("<img", html)

    @unittest.skipUnless(
        os.getenv("LISINSKI_FIG6_SOURCE") and os.getenv("LISINSKI_FIG6_RESULT"),
        "exact local fixtures unavailable",
    )
    def test_bad_receipt_and_catalog(self):
        d = Path(os.environ["LISINSKI_FIG6_RESULT"])
        s = Path(os.environ["LISINSKI_FIG6_SOURCE"])
        with tempfile.TemporaryDirectory() as tmp:
            bad = Path(tmp) / "bad.json"
            bad.write_bytes(
                (d / "final1.receipt.json").read_bytes().replace(b"entry_sha256", b"xxxxx_sha256")
            )
            with self.assertRaises(ValueError):
                load_lisinski_fig6_load_projection(d / "final1.json", bad, s, RESULT, row())
            r = row()
            r["entrypoint"] = {"path": "bad", "sha256": "bad"}
            with self.assertRaises(ValueError):
                load_lisinski_fig6_load_projection(
                    d / "final1.json", d / "final1.receipt.json", s, RESULT, r
                )

import os
import tempfile
import unittest
from pathlib import Path

from oeal.paper_experiments import load_manifest
from tools.workbench.paper_kang_svs_dynamic_evidence import (
    DOI,
    RESULT,
    load_kang_svs_dynamic_projection,
    render_local_kang_svs_dynamic,
)


def row():
    return next(r for r in load_manifest()["entries"] if r["doi"] == DOI)


class TestKangDynamicPanel(unittest.TestCase):
    def test_wrong_identity(self):
        with self.assertRaises(ValueError):
            load_kang_svs_dynamic_projection("a", "b", "c", "bad", {})

    @unittest.skipUnless(
        os.getenv("KANG_DYN_RESULT") and os.getenv("KANG_DYNAMIC_SOURCE"),
        "exact local fixtures unavailable",
    )
    def test_actual(self):
        d = Path(os.environ["KANG_DYN_RESULT"])
        s = Path(os.environ["KANG_DYNAMIC_SOURCE"])
        p = load_kang_svs_dynamic_projection(
            d / "final1.json", d / "final1.receipt.json", s, RESULT, row()
        )
        self.assertEqual(len(p["rows"]), 26)
        self.assertEqual(len(p["bad"]["native"]), 10)
        self.assertTrue(all("sparse_derived" not in r for r in p["rows"]))
        html = render_local_kang_svs_dynamic(p)
        for t in ("53/54", "44/54", "0.540925", "&lt;0.001"):
            self.assertIn(t, html)
        self.assertNotIn(str(s), html)
        self.assertNotIn("<img", html)

    @unittest.skipUnless(
        os.getenv("KANG_DYN_RESULT") and os.getenv("KANG_DYNAMIC_SOURCE"),
        "exact local fixtures unavailable",
    )
    def test_mutation(self):
        d = Path(os.environ["KANG_DYN_RESULT"])
        s = Path(os.environ["KANG_DYNAMIC_SOURCE"])
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "receipt.json"
            raw = (d / "final1.receipt.json").read_bytes()
            p.write_bytes(raw.replace(b"entry_sha256", b"xxxxx_sha256"))
            with self.assertRaises(ValueError):
                load_kang_svs_dynamic_projection(d / "final1.json", p, s, RESULT, row())
            r = row()
            r["entrypoint"] = {"path": "bad", "sha256": "bad"}
            with self.assertRaises(ValueError):
                load_kang_svs_dynamic_projection(
                    d / "final1.json", d / "final1.receipt.json", s, RESULT, r
                )

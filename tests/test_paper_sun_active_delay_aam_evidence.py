import os
import tempfile
import unittest
from pathlib import Path

from oeal.paper_experiments import load_manifest
from tools.workbench.paper_sun_active_delay_aam_evidence import (
    DOI,
    RESULT,
    load_sun_active_delay_aam_projection,
    render_local_sun_active_delay_aam,
)


def row():
    return next(x for x in load_manifest()["entries"] if x["doi"] == DOI.lower())


class TestSunPanel(unittest.TestCase):
    def test_wrong_identity(self):
        with self.assertRaises(ValueError):
            load_sun_active_delay_aam_projection("a", "b", "c", "bad", {})

    @unittest.skipUnless(
        os.getenv("SUN_ACTIVE_AAM") and os.getenv("SUN_ACTIVE_RESULT"),
        "exact local source unavailable",
    )
    def test_actual(self):
        d = Path(os.environ["SUN_ACTIVE_RESULT"])
        s = Path(os.environ["SUN_ACTIVE_AAM"])
        p = load_sun_active_delay_aam_projection(
            d / "final1.json", d / "final1.receipt.json", s, RESULT, row()
        )
        self.assertEqual(len(p["branches"]), 28)
        html = render_local_sun_active_delay_aam(p)
        for t in ("metadata-only/blocked", "0.707", "12,625", "25完成、3保护停止"):
            self.assertIn(t, html)
        self.assertNotIn(str(s), html)
        self.assertNotIn("<img", html)

    @unittest.skipUnless(
        os.getenv("SUN_ACTIVE_AAM") and os.getenv("SUN_ACTIVE_RESULT"),
        "exact local source unavailable",
    )
    def test_bad_receipt_and_admission(self):
        d = Path(os.environ["SUN_ACTIVE_RESULT"])
        s = Path(os.environ["SUN_ACTIVE_AAM"])
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "bad.json"
            p.write_bytes(
                (d / "final1.receipt.json").read_bytes().replace(b"entry_sha256", b"xxxxx_sha256")
            )
            with self.assertRaises(ValueError):
                load_sun_active_delay_aam_projection(d / "final1.json", p, s, RESULT, row())
            r = row()
            r["entrypoint"] = {}
            with self.assertRaises(ValueError):
                load_sun_active_delay_aam_projection(
                    d / "final1.json", d / "final1.receipt.json", s, RESULT, r
                )

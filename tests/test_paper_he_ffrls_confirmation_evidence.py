import copy
import json
import os
import shutil
import tempfile
import unittest
from pathlib import Path

from tools.workbench.paper_he_ffrls_confirmation_evidence import (
    DOI,
    LEDGER,
    ROOT,
    load_he_ffrls_confirmation_projection,
    render_local_he_ffrls_confirmation,
)

ROW = next(
    r
    for r in json.loads((ROOT / "src/oeal/data/paper-experiments.json").read_text())["entries"]
    if r["doi"] == DOI
)
FIXTURE = os.environ.get("OEAL_CONFIRMATION_HE")


class HeLocalConfirmationTest(unittest.TestCase):
    def test_wrong_identity_before_read(self):
        with self.assertRaises(ValueError):
            load_he_ffrls_confirmation_projection("/nonexistent", "0" * 64, ROW)
        row = copy.deepcopy(ROW)
        row["cohort_ref"]["group"] = "classic36"
        with self.assertRaises(ValueError):
            load_he_ffrls_confirmation_projection("/nonexistent", LEDGER, row)

    @unittest.skipUnless(FIXTURE, "operator exact He receipt not supplied")
    def test_actual_projection(self):
        p = load_he_ffrls_confirmation_projection(Path(FIXTURE), LEDGER, ROW)
        html = render_local_he_ffrls_confirmation(p)
        self.assertEqual(
            html,
            render_local_he_ffrls_confirmation(
                load_he_ffrls_confirmation_projection(Path(FIXTURE), LEDGER, ROW)
            ),
        )
        self.assertIn("384 行", html)
        self.assertIn("80 个", html)
        self.assertIn("12 次冻结", html)
        self.assertIn("7.67045", html)
        self.assertIn("未通过本确认", html)
        self.assertNotIn(".csv", html)
        self.assertNotIn(FIXTURE, html)
        self.assertNotIn("<script", html)

    @unittest.skipUnless(FIXTURE, "operator exact He receipt not supplied")
    def test_tampered_files_and_alias(self):
        for name in (
            "confirmation.json",
            "model.json",
            "trace.csv",
            "independent-cases.csv",
            f"ledger/{LEDGER}.json",
        ):
            with self.subTest(name=name), tempfile.TemporaryDirectory() as tmp:
                p = Path(tmp) / "case"
                shutil.copytree(FIXTURE, p)
                with (p / name).open("ab") as f:
                    f.write(b"\n")
                with self.assertRaises(ValueError):
                    load_he_ffrls_confirmation_projection(p, LEDGER, ROW)
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "case"
            shutil.copytree(FIXTURE, p)
            (p / "trace.csv").unlink()
            (p / "trace.csv").symlink_to(Path(FIXTURE) / "trace.csv")
            with self.assertRaises(ValueError):
                load_he_ffrls_confirmation_projection(p, LEDGER, ROW)

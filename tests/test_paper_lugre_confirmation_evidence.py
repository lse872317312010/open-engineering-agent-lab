import copy
import json
import os
import shutil
import tempfile
import unittest
from pathlib import Path

from tools.workbench.paper_lugre_confirmation_evidence import (
    DOI,
    LEDGER,
    ROOT,
    load_lugre_confirmation_projection,
    render_local_lugre_confirmation,
)

ROW = next(
    r
    for r in json.loads((ROOT / "src/oeal/data/paper-experiments.json").read_text())["entries"]
    if r["doi"] == DOI
)
FIXTURE = os.environ.get("OEAL_CONFIRMATION_LUGRE")


class LuGreLocalConfirmationTest(unittest.TestCase):
    def test_wrong_identity(self):
        with self.assertRaises(ValueError):
            load_lugre_confirmation_projection("/nonexistent", "0" * 64, ROW)
        row = copy.deepcopy(ROW)
        row["cohort_ref"]["id"] = "6.2"
        with self.assertRaises(ValueError):
            load_lugre_confirmation_projection("/nonexistent", LEDGER, row)

    @unittest.skipUnless(FIXTURE, "operator exact LuGre receipt not supplied")
    def test_actual_projection(self):
        p = load_lugre_confirmation_projection(Path(FIXTURE), LEDGER, ROW)
        html = render_local_lugre_confirmation(p)
        self.assertEqual(
            html,
            render_local_lugre_confirmation(
                load_lugre_confirmation_projection(Path(FIXTURE), LEDGER, ROW)
            ),
        )
        for token in (
            "240 次",
            "24 个",
            "307.982 N",
            "21.737 倍",
            "不是总摩擦功率",
            "不是作者实际采样周期",
        ):
            self.assertIn(token, html)
        self.assertNotIn(FIXTURE, html)
        self.assertNotIn(".csv", html)
        self.assertNotIn("<script", html)

    @unittest.skipUnless(FIXTURE, "operator exact LuGre receipt not supplied")
    def test_tampered_files_and_alias(self):
        for name in (
            "confirmation.json",
            "model.json",
            "trace.csv",
            "independent-cases.csv",
            f"ledger/{LEDGER}.json",
        ):
            with self.subTest(name=name), tempfile.TemporaryDirectory() as tmp:
                p = Path(tmp) / "fixture"
                shutil.copytree(FIXTURE, p)
                with (p / name).open("ab") as f:
                    f.write(b"\n")
                with self.assertRaises(ValueError):
                    load_lugre_confirmation_projection(p, LEDGER, ROW)
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "fixture"
            shutil.copytree(FIXTURE, p)
            (p / "trace.csv").unlink()
            (p / "trace.csv").symlink_to(Path(FIXTURE) / "trace.csv")
            with self.assertRaises(ValueError):
                load_lugre_confirmation_projection(p, LEDGER, ROW)

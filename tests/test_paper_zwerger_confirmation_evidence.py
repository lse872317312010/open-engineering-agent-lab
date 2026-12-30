import copy
import os
import shutil
import tempfile
import unittest
from pathlib import Path

from benchmarks.paper_inventory import inventory
from tools.workbench.paper_zwerger_confirmation_evidence import (
    DOI,
    LEDGER,
    load_zwerger_confirmation_projection,
    render_local_zwerger_confirmation,
)

ROW = next(r for r in inventory()[0] if r["doi"] == DOI)
FIXTURE = os.environ.get("OEAL_CONFIRMATION_ZWERGER")


class ZwergerLocalConfirmationTest(unittest.TestCase):
    def test_wrong_historical_identity(self):
        with self.assertRaises(ValueError):
            load_zwerger_confirmation_projection("/nonexistent", "0" * 64, ROW)
        wrong = copy.deepcopy(ROW)
        wrong["publication"] = "claimed hardware verified"
        with self.assertRaises(ValueError):
            load_zwerger_confirmation_projection("/nonexistent", LEDGER, wrong)

    @unittest.skipUnless(FIXTURE, "operator exact Zwerger receipt not supplied")
    def test_actual_projection(self):
        p = load_zwerger_confirmation_projection(Path(FIXTURE), LEDGER, ROW)
        html = render_local_zwerger_confirmation(p)
        self.assertEqual(
            html,
            render_local_zwerger_confirmation(
                load_zwerger_confirmation_projection(Path(FIXTURE), LEDGER, ROW)
            ),
        )
        for token in (
            "19 个",
            "24 组",
            "200 拍",
            "18 拍",
            "0.289797 µH",
            "标签倒置",
            "未证明真实电机参数辨识",
        ):
            self.assertIn(token, html)
        self.assertNotIn(FIXTURE, html)
        self.assertNotIn(".csv", html)
        self.assertNotIn("<script", html)

    @unittest.skipUnless(FIXTURE, "operator exact Zwerger receipt not supplied")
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
                    load_zwerger_confirmation_projection(p, LEDGER, ROW)
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "fixture"
            shutil.copytree(FIXTURE, p)
            (p / "trace.csv").unlink()
            (p / "trace.csv").symlink_to(Path(FIXTURE) / "trace.csv")
            with self.assertRaises(ValueError):
                load_zwerger_confirmation_projection(p, LEDGER, ROW)

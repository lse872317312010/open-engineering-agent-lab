import copy
import json
import os
import shutil
import tempfile
import unittest
from pathlib import Path

from benchmarks.paper_inventory import classic_inventory
from tools.workbench.paper_briz_confirmation_evidence import (
    LEDGER,
    _digest,
    _native_checks,
    load_briz_confirmation_projection,
    render_local_briz_confirmation,
)

ROW = next(r for r in classic_inventory()[0] if r["id"] == "5.1")
FIXTURE = os.environ.get("OEAL_CONFIRMATION_BRIZ")


class BrizLocalConfirmationTest(unittest.TestCase):
    def test_wrong_identity(self):
        with self.assertRaises(ValueError):
            load_briz_confirmation_projection("/nonexistent", "0" * 64, ROW)
        row = copy.deepcopy(ROW)
        row["id"] = "5.2"
        with self.assertRaises(ValueError):
            load_briz_confirmation_projection("/nonexistent", LEDGER, row)
        with self.assertRaises(ValueError):
            load_briz_confirmation_projection("/nonexistent", LEDGER, {"doi": "10.1109/28.845057"})

    @unittest.skipUnless(FIXTURE, "operator exact Briz receipt not supplied")
    def test_actual_projection(self):
        p = load_briz_confirmation_projection(Path(FIXTURE), LEDGER, ROW)
        html = render_local_briz_confirmation(p)
        self.assertEqual(
            html,
            render_local_briz_confirmation(
                load_briz_confirmation_projection(Path(FIXTURE), LEDGER, ROW)
            ),
        )
        for token in (
            "240 个",
            "1,000 个",
            "0.00825199",
            "10.9986 A",
            "9.73913 ± 0.347826 A",
            "均未进入容差带",
            "不是新的原生仿真运行",
            "灵敏度补充证据分开",
        ):
            self.assertIn(token, html)
        self.assertNotIn(FIXTURE, html)
        self.assertNotIn(".csv", html)
        self.assertNotIn("<script", html)

    @unittest.skipUnless(FIXTURE, "operator exact Briz receipt not supplied")
    def test_tampered_files_and_alias(self):
        for name in (
            "confirmation.json",
            "model.json",
            "trace.csv",
            "independent-cases.csv",
            "native-checks.csv",
            f"ledger/{LEDGER}.json",
        ):
            with self.subTest(name=name), tempfile.TemporaryDirectory() as tmp:
                p = Path(tmp) / "fixture"
                shutil.copytree(FIXTURE, p)
                with (p / name).open("ab") as f:
                    f.write(b"\n")
                with self.assertRaises(ValueError):
                    load_briz_confirmation_projection(p, LEDGER, ROW)
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "fixture"
            shutil.copytree(FIXTURE, p)
            (p / "native-checks.csv").unlink()
            (p / "native-checks.csv").symlink_to(Path(FIXTURE) / "native-checks.csv")
            with self.assertRaises(ValueError):
                load_briz_confirmation_projection(p, LEDGER, ROW)

    @unittest.skipUnless(FIXTURE, "operator exact Briz receipt not supplied")
    def test_native_semantics_even_with_rehashed_csv(self):
        root = Path(FIXTURE)
        report = json.loads((root / "confirmation.json").read_text())["native_archived_replay"]
        original = (root / "native-checks.csv").read_bytes()
        self.assertIn(b"1000,0.1,0.0,,", original)
        mutations = (
            original.replace(b"1000,0.1,0.0,,", b"1000,0.1,0.0,0.0,0.0"),
            original.replace(b"1,0.0001,0.0,", b"1,0.0002,0.0,"),
            original.replace(b"1,0.0001,0.0,", b"1,0.0001,nan,"),
        )
        for raw in mutations:
            self.assertNotEqual(raw, original)
            with tempfile.TemporaryDirectory() as tmp:
                p = Path(tmp)
                (p / "native-checks.csv").write_bytes(raw)
                with self.assertRaises(ValueError):
                    _native_checks(p, _digest(raw), report)

"""Exact local receipt projection checks; operator-owned fixture dirs optional."""

import copy
import json
import os
import shutil
import tempfile
import unittest
from pathlib import Path

from tools.workbench.paper_confirmation_evidence import (
    PROFILES,
    ROOT,
    load_confirmation_projection,
    render_local_confirmation,
)

CATALOG = json.loads((ROOT / "src/oeal/data/paper-experiments.json").read_text())["entries"]


def row(profile):
    return next(r for r in CATALOG if r["doi"] == PROFILES[profile]["doi"])


def fixture(profile):
    return os.environ.get("OEAL_CONFIRMATION_" + profile.upper())


class ConfirmationPanelTest(unittest.TestCase):
    def test_wrong_identity_before_read(self):
        for key, pin in PROFILES.items():
            with self.subTest(key=key):
                with self.assertRaises(ValueError):
                    load_confirmation_projection("/nonexistent", "0" * 64, key, row(key))
                wrong = copy.deepcopy(row(key))
                wrong["doi"] = "10.0000/wrong"
                with self.assertRaises(ValueError):
                    load_confirmation_projection("/nonexistent", pin["ledger"], key, wrong)

    @unittest.skipUnless(all(fixture(k) for k in PROFILES), "operator receipts not supplied")
    def test_all_actual_receipts(self):
        for key, pin in PROFILES.items():
            with self.subTest(key=key):
                p = load_confirmation_projection(Path(fixture(key)), pin["ledger"], key, row(key))
                html = render_local_confirmation(p)
                self.assertEqual(
                    html,
                    render_local_confirmation(
                        load_confirmation_projection(
                            Path(fixture(key)), pin["ledger"], key, row(key)
                        )
                    ),
                )
                self.assertIn("仅采样算法", html)
                self.assertIn("闭环", html)
                self.assertNotIn(str(fixture(key)), html)
                self.assertNotIn(".csv", html)
                self.assertNotIn("<script", html)
                self.assertEqual(p["ticks"], pin["ticks"])
                self.assertEqual(p["cases"], pin["cases"])
                self.assertLess(max(p["errors"].values()), 1e-10)
                if key == "zezula":
                    self.assertIn("0.185568", html)
                else:
                    self.assertIn("负对照数值", html)

    @unittest.skipUnless(fixture("zezula"), "operator receipt not supplied")
    def test_mutations_fail_closed(self):
        pin = PROFILES["zezula"]
        for file in (
            "confirmation.json",
            "trace.csv",
            "independent-cases.csv",
            "model.json",
            f"ledger/{pin['ledger']}.json",
        ):
            with self.subTest(file=file), tempfile.TemporaryDirectory() as tmp:
                directory = Path(tmp) / "fixture"
                shutil.copytree(fixture("zezula"), directory)
                with (directory / file).open("ab") as f:
                    f.write(b"\n")
                with self.assertRaises(ValueError):
                    load_confirmation_projection(directory, pin["ledger"], "zezula", row("zezula"))
        with tempfile.TemporaryDirectory() as tmp:
            directory = Path(tmp) / "fixture"
            shutil.copytree(fixture("zezula"), directory)
            (directory / "trace.csv").unlink()
            (directory / "trace.csv").symlink_to(Path(fixture("zezula")) / "trace.csv")
            with self.assertRaises(ValueError):
                load_confirmation_projection(directory, pin["ledger"], "zezula", row("zezula"))

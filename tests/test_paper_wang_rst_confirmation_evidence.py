import copy
import json
import os
import shutil
import tempfile
import unittest
from pathlib import Path

from tools.workbench.paper_wang_rst_confirmation_evidence import (
    DOI,
    LEDGER,
    ROOT,
    load_wang_rst_confirmation_projection,
    render_local_wang_rst_confirmation,
)

ROW = next(
    r
    for r in json.loads((ROOT / "src/oeal/data/paper-experiments.json").read_text())["entries"]
    if r["doi"] == DOI
)
FIXTURE = os.environ.get("OEAL_CONFIRMATION_WANG_RST")


class WangRSTLocalConfirmationTest(unittest.TestCase):
    def test_wrong_identity(self):
        with self.assertRaises(ValueError):
            load_wang_rst_confirmation_projection("/nonexistent", "0" * 64, ROW)
        wrong = copy.deepcopy(ROW)
        wrong["entrypoint"]["path"] = "benchmarks/wang_rst_binding.py"
        with self.assertRaises(ValueError):
            load_wang_rst_confirmation_projection("/nonexistent", LEDGER, wrong)

    @unittest.skipUnless(FIXTURE, "operator exact Wang receipt not supplied")
    def test_actual_projection(self):
        p = load_wang_rst_confirmation_projection(Path(FIXTURE), LEDGER, ROW)
        html = render_local_wang_rst_confirmation(p)
        self.assertEqual(
            html,
            render_local_wang_rst_confirmation(
                load_wang_rst_confirmation_projection(Path(FIXTURE), LEDGER, ROW)
            ),
        )
        for token in (
            "300 次",
            "41 组",
            "31.0104 V",
            "206.043 A",
            "75.6105 V",
            "114.655 V",
            "27.7128 V",
        ):
            self.assertIn(token, html)
        self.assertNotIn(FIXTURE, html)
        self.assertNotIn(".csv", html)
        self.assertNotIn("<script", html)
        self.assertIn("硬件验收", html)

    @unittest.skipUnless(FIXTURE, "operator exact Wang receipt not supplied")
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
                    load_wang_rst_confirmation_projection(p, LEDGER, ROW)
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "fixture"
            shutil.copytree(FIXTURE, p)
            (p / "trace.csv").unlink()
            (p / "trace.csv").symlink_to(Path(FIXTURE) / "trace.csv")
            with self.assertRaises(ValueError):
                load_wang_rst_confirmation_projection(p, LEDGER, ROW)

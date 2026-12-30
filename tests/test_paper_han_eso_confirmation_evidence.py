import copy
import json
import os
import shutil
import tempfile
import unittest
from fractions import Fraction
from pathlib import Path

from benchmarks.paper_inventory import classic_inventory
from tools.workbench.paper_han_eso_confirmation_evidence import (
    LEDGER,
    _check_certificate,
    load_han_eso_confirmation_projection,
    render_local_han_eso_confirmation,
)

ROW = next(r for r in classic_inventory()[0] if r["id"] == "2.4")
FIXTURE = os.environ.get("OEAL_CONFIRMATION_HAN")


class HanLocalConfirmationTest(unittest.TestCase):
    def test_wrong_identity(self):
        with self.assertRaises(ValueError):
            load_han_eso_confirmation_projection("/nonexistent", "0" * 64, ROW)
        row = copy.deepcopy(ROW)
        row["id"] = "2.5"
        with self.assertRaises(ValueError):
            load_han_eso_confirmation_projection("/nonexistent", LEDGER, row)
        with self.assertRaises(ValueError):
            load_han_eso_confirmation_projection(
                "/nonexistent", LEDGER, {"doi": "10.1109/TIE.2008.2011621"}
            )

    @unittest.skipUnless(FIXTURE, "operator exact Han receipt not supplied")
    def test_actual_projection(self):
        p = load_han_eso_confirmation_projection(Path(FIXTURE), LEDGER, ROW)
        html = render_local_han_eso_confirmation(p)
        self.assertEqual(
            html,
            render_local_han_eso_confirmation(
                load_han_eso_confirmation_projection(Path(FIXTURE), LEDGER, ROW)
            ),
        )
        for token in (
            "4,000 个",
            "15625 s⁻²",
            "严格位于单位圆内",
            "第 2 阶严格 Schur 条件失败",
            "不是原作者的时钟",
            "Eq11 跟踪微分器解释未因此被确认",
            "无作者实验或硬件验收",
        ):
            self.assertIn(token, html)
        self.assertNotIn(FIXTURE, html)
        self.assertNotIn(".csv", html)
        self.assertNotIn("<script", html)

    @unittest.skipUnless(FIXTURE, "operator exact Han receipt not supplied")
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
                    load_han_eso_confirmation_projection(p, LEDGER, ROW)
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "fixture"
            shutil.copytree(FIXTURE, p)
            (p / "trace.csv").unlink()
            (p / "trace.csv").symlink_to(Path(FIXTURE) / "trace.csv")
            with self.assertRaises(ValueError):
                load_han_eso_confirmation_projection(p, LEDGER, ROW)

    @unittest.skipUnless(FIXTURE, "operator exact Han receipt not supplied")
    def test_schur_negative_without_report_hash(self):
        c = json.loads((Path(FIXTURE) / "confirmation.json").read_text())["checks"]
        good = c["exact_source_ideal_schur"]
        args = Fraction(1), Fraction(1, 3), Fraction(1, 32)
        _check_certificate(good, *args, True)
        for tweak in (
            {"strictly_inside_unit_circle": False},
            {"characteristic": ["1", "-2", "4/3", "-1/3"]},
            {"schur_margins": ["1", "1", "1"]},
        ):
            with self.assertRaises(ValueError):
                _check_certificate(good | tweak, *args, True)

"""Sealed numerical projection, exact source optional."""

import os
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from tools.workbench import paper_wu_damped_deadbeat_pll_evidence as panel

FIXTURE = os.environ.get("OEAL_WU_DDCPLL_EVIDENCE_ROOT")


class WuPanelGuards(unittest.TestCase):
    def test_untrusted_and_linked(self):
        with self.assertRaisesRegex(ValueError, "untrusted"):
            panel.load_wu_damped_deadbeat_pll_projection("/not/needed", "0" * 64)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            file = root / "result.json"
            file.write_bytes(b"bad")
            with self.assertRaisesRegex(ValueError, "identity"):
                panel.check_json(root, file.name, "0" * 64, 3)
            link = root / "link.json"
            link.symlink_to(file)
            with self.assertRaisesRegex(ValueError, "linked"):
                panel.check_json(root, link.name, "0" * 64, 3)


@unittest.skipUnless(FIXTURE, "operator-local exact Wu result and reviewed receipt required")
class WuPanelActual(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        for name in ("result.json", "receipt.json"):
            shutil.copyfile(Path(FIXTURE) / name, self.root / name)

    def test_projection(self):
        with patch("builtins.__import__", wraps=__import__) as importer:
            view = panel.load_wu_damped_deadbeat_pll_projection(self.root)
            html = panel.render_local_wu_damped_deadbeat_pll(view)
        self.assertFalse(
            any(
                c.args and c.args[0].startswith(("numpy", "scipy", "PIL"))
                for c in importer.call_args_list
            )
        )
        self.assertEqual(len(view["math"]["eq27"]), 4)
        self.assertEqual(len(view["math"]["pll"]), 8)
        self.assertEqual(len(view["native"]), 20)
        self.assertTrue(all("trace" not in x for x in view["native"] + view["math"]["pll"]))
        for value in (
            "Typhoon HIL",
            "不是实际电机硬件验证",
            "2 kHz",
            "9极对",
            "Eq22字面重复id",
            "R−jω",
            "R+jω",
            "3.661/12.205",
            "5e-5 rad",
            "75–104 ms",
            "λ=1.05发散",
            "未复现高频注入解调",
            "共2,000",
            "1.047e-08",
            "0.109174",
            "0.129809",
            "七项核心依赖校验通过",
        ):
            self.assertIn(value, html)
        self.assertNotIn(str(self.root), html)
        self.assertNotIn("source.pdf", html)
        self.assertNotIn("<img", html)

    def test_mutation(self):
        for name in ("result.json", "receipt.json"):
            path = self.root / name
            raw = path.read_bytes()
            path.write_bytes(raw[:-1] + b"x")
            with self.assertRaisesRegex(ValueError, "identity"):
                panel.load_wu_damped_deadbeat_pll_projection(self.root)
            path.write_bytes(raw)
        for path in ("benchmarks/wu_damped_deadbeat_pll.py", "src/oeal/algorithm_model.py"):
            with patch.dict(panel.CORE, {path: "0" * 64}):
                with self.assertRaisesRegex(ValueError, "identity"):
                    panel.load_wu_damped_deadbeat_pll_projection(self.root)

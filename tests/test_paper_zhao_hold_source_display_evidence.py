"""Sealed numerical-only original figure evidence panel."""

import os
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from tools.workbench import paper_zhao_hold_source_display_evidence as panel

FIXTURE = os.environ.get("OEAL_ZHAO_HOLD_EVIDENCE_ROOT")


class ZhaoPanelGuards(unittest.TestCase):
    def test_untrusted_and_linked(self):
        with self.assertRaisesRegex(ValueError, "untrusted"):
            panel.load_zhao_hold_source_display_projection("/not/needed", "0" * 64)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            p = root / "result.json"
            p.write_bytes(b"bad")
            with self.assertRaisesRegex(ValueError, "identity"):
                panel.checked_json(root, p.name, "0" * 64, 3)
            link = root / "link.json"
            link.symlink_to(p)
            with self.assertRaisesRegex(ValueError, "linked"):
                panel.checked_json(root, link.name, "0" * 64, 3)


@unittest.skipUnless(FIXTURE, "operator-local reviewed Zhao result and receipt required")
class ZhaoPanelActual(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        for name in ("result.json", "receipt.json"):
            shutil.copyfile(Path(FIXTURE) / name, self.root / name)

    def test_projection(self):
        with patch("builtins.__import__", wraps=__import__) as importer:
            view = panel.load_zhao_hold_source_display_projection(self.root)
            html = panel.render_local_zhao_hold_source_display(view)
        self.assertFalse(
            any(
                c.args and c.args[0].startswith(("numpy", "scipy", "PIL"))
                for c in importer.call_args_list
            )
        )
        self.assertEqual(len(view["figure13"]), 2)
        self.assertEqual(len(view["figure16"]), 2)
        self.assertEqual(sum(len(x["rows"]) for x in view["figure13"]), 6)
        self.assertFalse(
            any("last_certain_below_px" in row for x in view["figure13"] for row in x["rows"])
        )
        for text in (
            "45 ms滑动平均",
            "持续50 ms",
            "54.819",
            "1.0000–1.0578",
            "1.364 ± 0.079",
            "0.5307–0.6029",
            "0.827 ± 0.048",
            ".920 s",
            ".934 s",
            "1.080 s",
            "0.160 s",
            "16慢周期",
            "0.61432",
            "53.3 µV",
            "80 µV",
            "160 µV",
            "40 µV",
            "寄存器变化严格为0",
            "也不证明实际漂移",
            "不改写物理PWM电压",
            "THD₂:₂₀",
            "仅2–20次谐波（非全频谱）",
            "不替换既有实验",
        ):
            self.assertIn(text, html)
        self.assertNotIn(str(self.root), html)
        self.assertNotIn("source.pdf", html)
        self.assertNotIn("<img", html)

    def test_identity_mismatch(self):
        for name in ("result.json", "receipt.json"):
            p = self.root / name
            raw = p.read_bytes()
            p.write_bytes(raw[:-1] + b"x")
            with self.assertRaisesRegex(ValueError, "identity"):
                panel.load_zhao_hold_source_display_projection(self.root)
            p.write_bytes(raw)
        for name in (
            "benchmarks/zhao_hold_source_display.py",
            "benchmarks/frontier_zhao_voltage.py",
        ):
            with patch.dict(panel.CORE, {name: "0" * 64}):
                with self.assertRaisesRegex(ValueError, "identity"):
                    panel.load_zhao_hold_source_display_projection(self.root)

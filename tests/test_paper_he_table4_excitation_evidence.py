"""Sealed private He Table4 excitation panel."""

import os
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from tools.workbench import paper_he_table4_excitation_evidence as panel

FIXTURE = os.environ.get("OEAL_HE_TABLE4_EXCITATION_EVIDENCE_ROOT")


class HePanelGuards(unittest.TestCase):
    def test_untrusted_and_linked(self):
        with self.assertRaisesRegex(ValueError, "untrusted"):
            panel.load_he_table4_excitation_projection("/not/needed", "0" * 64)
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


@unittest.skipUnless(FIXTURE, "operator-local reviewed He result and receipt required")
class HePanelActual(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        for name in ("result.json", "receipt.json"):
            shutil.copyfile(Path(FIXTURE) / name, self.root / name)

    def test_projection(self):
        with patch("builtins.__import__", wraps=__import__) as importer:
            view = panel.load_he_table4_excitation_projection(self.root)
            html = panel.render_local_he_table4_excitation(view)
        self.assertFalse(
            any(
                c.args and c.args[0].startswith(("numpy", "scipy", "PIL"))
                for c in importer.call_args_list
            )
        )
        self.assertEqual(len(view["rows"]), 6)
        for value in (
            "严格导入通过",
            "Table4 3 Nm与0.5 A",
            "10 Hz明确来自§4.1",
            "在Table4未重复声明，仅作为条件沿用",
            "380 V是额定电压",
            "零注入整周期端点秩2，双半周期秩3",
            "73373.29",
            "132.22",
            "758.70",
            "349",
            "184",
            "oracle峰 V",
            "4,800",
            "9.196e-09",
            "2.737e-10",
            ".01693/.03897/.17954A",
            "不是作者实际采样",
            "八项依赖",
        ):
            self.assertIn(value, html)
        self.assertNotIn(str(self.root), html)
        self.assertNotIn("source.pdf", html)
        self.assertNotIn("<img", html)

    def test_identity_mismatch(self):
        for name in ("result.json", "receipt.json"):
            p = self.root / name
            raw = p.read_bytes()
            p.write_bytes(raw[:-1] + b"x")
            with self.assertRaisesRegex(ValueError, "identity"):
                panel.load_he_table4_excitation_projection(self.root)
            p.write_bytes(raw)
        for name in ("benchmarks/he_table4_excitation.py", "benchmarks/he_zoh_binding.py"):
            with patch.dict(panel.CORE, {name: "0" * 64}):
                with self.assertRaisesRegex(ValueError, "identity"):
                    panel.load_he_table4_excitation_projection(self.root)

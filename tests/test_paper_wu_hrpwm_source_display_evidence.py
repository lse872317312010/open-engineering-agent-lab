"""Private sealed source display projection."""

import os
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from tools.workbench import paper_wu_hrpwm_source_display_evidence as panel

FIXTURE = os.environ.get("OEAL_WU_HRPWM_DISPLAY_EVIDENCE_ROOT")


class WuPanelGuards(unittest.TestCase):
    def test_untrusted_and_linked(self):
        with self.assertRaisesRegex(ValueError, "untrusted"):
            panel.load_wu_hrpwm_source_display_projection("/not/needed", "0" * 64)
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


@unittest.skipUnless(FIXTURE, "operator-local reviewed HRPWM result and receipt required")
class WuPanelActual(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        for name in ("result.json", "receipt.json"):
            shutil.copyfile(Path(FIXTURE) / name, self.root / name)

    def test_projection(self):
        with patch("builtins.__import__", wraps=__import__) as importer:
            view = panel.load_wu_hrpwm_source_display_projection(self.root)
            html = panel.render_local_wu_hrpwm_source_display(view)
        self.assertFalse(
            any(
                c.args and c.args[0].startswith(("numpy", "scipy", "PIL"))
                for c in importer.call_args_list
            )
        )
        self.assertEqual(len(view["figure11"]), 2)
        self.assertEqual(len(view["figure15"]), 2)
        for value in (
            "37,468,741 B",
            "严格导入因超出大小上限拒绝",
            "797.009/799.858 ps",
            "30个间隔",
            "3.9957 ns",
            "4.1880 ns",
            "64.1 ps",
            "31.7 ps RMS",
            "10 mA幅度",
            "40 kSPS",
            "4.6394/2.2996 mA",
            "50.433%",
            "3.1138/1.3353 mA",
            "固定拟合区间重叠",
            "未取得原始数据",
        ):
            self.assertIn(value, html)
        self.assertNotIn(str(self.root), html)
        self.assertNotIn("paper.pdf", html)
        self.assertNotIn("<img", html)

    def test_identity_mismatch(self):
        for name in ("result.json", "receipt.json"):
            p = self.root / name
            raw = p.read_bytes()
            p.write_bytes(raw[:-1] + b"x")
            with self.assertRaisesRegex(ValueError, "identity"):
                panel.load_wu_hrpwm_source_display_projection(self.root)
            p.write_bytes(raw)
        for name in ("benchmarks/wu_hrpwm_source_display.py", "benchmarks/frontier_wu_hrpwm.py"):
            with patch.dict(panel.CORE, {name: "0" * 64}):
                with self.assertRaisesRegex(ValueError, "identity"):
                    panel.load_wu_hrpwm_source_display_projection(self.root)

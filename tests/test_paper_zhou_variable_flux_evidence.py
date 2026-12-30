"""Zhou exact fixture and source-agnostic panel tests."""

import os
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from tools.workbench import paper_zhou_variable_flux_evidence as panel

FIXTURE = os.environ.get("OEAL_ZHOU_EVIDENCE_ROOT")


class ZhouPanelGuards(unittest.TestCase):
    def test_untrusted_and_linked(self):
        with self.assertRaisesRegex(ValueError, "untrusted"):
            panel.load_zhou_variable_flux_projection("/not/needed", "0" * 64)
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            path = root / "result.json"
            path.write_bytes(b"bad")
            with self.assertRaisesRegex(ValueError, "identity"):
                panel.checked_json(root, "result.json", "0" * 64, 3)
            linked = root / "link.json"
            linked.symlink_to(path)
            with self.assertRaisesRegex(ValueError, "linked"):
                panel.checked_json(root, "link.json", "0" * 64, 3)


@unittest.skipUnless(FIXTURE, "operator-local reviewed receipt absent")
class ZhouPanelActual(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        for name in ("result.json", "receipt.json"):
            shutil.copyfile(Path(FIXTURE) / name, self.root / name)

    def test_exact_source_agnostic_projection(self):
        with patch("builtins.__import__", wraps=__import__) as importer:
            view = panel.load_zhou_variable_flux_projection(self.root)
            html = panel.render_local_zhou_variable_flux(view)
        self.assertFalse(
            any(
                c.args and c.args[0].startswith(("scipy", "numpy", "PIL"))
                for c in importer.call_args_list
            )
        )
        self.assertEqual(len(view["rows"]), 24)
        self.assertEqual(html.count("<polyline"), 8)
        for word in (
            "74,978,292",
            "empty or oversized input",
            "28.701",
            "速度3/4、角度2/4",
            "110,000",
            "2,640,000",
            "8.583e-08",
            "0.10304",
            "0.158829",
            "40001.24",
            "62327.58",
            "相反角度",
            "ε=0",
            "未优于固定高增益",
            "没有作者启动、PLL",
            "111个实际保留点",
        ):
            self.assertIn(word, html)
        self.assertNotIn(str(self.root), html)
        self.assertNotIn("source.pdf", html)
        self.assertNotIn("<img", html)

    def test_mutation_and_entry_binding(self):
        for name in ("result.json", "receipt.json"):
            p = self.root / name
            raw = p.read_bytes()
            p.write_bytes(raw[:-1] + b"x")
            with self.assertRaisesRegex(ValueError, "identity"):
                panel.load_zhou_variable_flux_projection(self.root)
            p.write_bytes(raw)
        with patch.object(panel, "ENTRY_SHA", "0" * 64):
            with self.assertRaisesRegex(ValueError, "identity"):
                panel.load_zhou_variable_flux_projection(self.root)

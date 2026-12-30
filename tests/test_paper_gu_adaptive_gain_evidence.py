"""Gu exact identity and source-agnostic projection tests."""

import os
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from tools.workbench import paper_gu_adaptive_gain_evidence as panel

FIXTURE = os.environ.get("OEAL_GU_ADAPTIVE_GAIN_EVIDENCE_ROOT")


class GuPanelGuards(unittest.TestCase):
    def test_untrusted_and_linked(self):
        with self.assertRaisesRegex(ValueError, "untrusted"):
            panel.load_gu_adaptive_gain_projection("/not/needed", "0" * 64)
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
class GuPanelActual(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        for name in ("result.json", "receipt.json"):
            shutil.copyfile(Path(FIXTURE) / name, self.root / name)

    def test_exact_source_agnostic_projection(self):
        with patch("builtins.__import__", wraps=__import__) as importer:
            view = panel.load_gu_adaptive_gain_projection(self.root)
            html = panel.render_local_gu_adaptive_gain(view)
        self.assertFalse(
            any(
                c.args and c.args[0].startswith(("scipy", "numpy", "PIL"))
                for c in importer.call_args_list
            )
        )
        self.assertEqual(len(view["figures"]), 8)
        self.assertEqual(len(view["rows"]), 162)
        self.assertEqual(len(view["selected"]), 6)
        self.assertEqual(html.count("<polyline"), 6)
        for word in (
            "6,000",
            "323,838",
            "2.511e-11",
            "229.885057",
            "231.469",
            "228.671",
            "226.300",
            "不可独立辨认",
            "addition/subtraction dimensions differ",
            "229.708430",
            "229.837974",
            "-3.555264",
            "1479",
            "未激励",
            "非作者完整MPC",
            "无原作者图线",
        ):
            self.assertIn(word.replace("-", "−") if word == "-3.555264" else word, html)
        self.assertNotIn(str(self.root), html)
        self.assertNotIn("source.pdf", html)
        self.assertNotIn("<img", html)

    def test_mutation_and_entry_binding(self):
        for name in ("result.json", "receipt.json"):
            p = self.root / name
            raw = p.read_bytes()
            p.write_bytes(raw[:-1] + b"x")
            with self.assertRaisesRegex(ValueError, "identity"):
                panel.load_gu_adaptive_gain_projection(self.root)
            p.write_bytes(raw)
        with patch.object(panel, "ENTRY_SHA", "0" * 64):
            with self.assertRaisesRegex(ValueError, "identity"):
                panel.load_gu_adaptive_gain_projection(self.root)

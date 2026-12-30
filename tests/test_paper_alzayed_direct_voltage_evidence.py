"""Private Alzayed exact result projection guards."""

import os
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from tools.workbench import paper_alzayed_direct_voltage_evidence as panel

FIXTURE = os.environ.get("OEAL_ALZAYED_DIRECT_VOLTAGE_EVIDENCE_ROOT")


class AlzayedPanelGuards(unittest.TestCase):
    def test_untrusted_mutated_and_linked(self):
        with self.assertRaisesRegex(ValueError, "untrusted"):
            panel.load_alzayed_direct_voltage_projection("/unused", "0" * 64)
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            p = root / "result.json"
            p.write_bytes(b"bad")
            with self.assertRaisesRegex(ValueError, "identity"):
                panel.checked_json(root, "result.json", "0" * 64, 3)
            linked = root / "linked.json"
            linked.symlink_to(p)
            with self.assertRaisesRegex(ValueError, "linked"):
                panel.checked_json(root, "linked.json", "0" * 64, 3)


@unittest.skipUnless(FIXTURE, "operator-local reviewed receipt absent")
class AlzayedPanelActual(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        for name in ("result.json", "receipt.json"):
            shutil.copyfile(Path(FIXTURE) / name, self.root / name)

    def test_exact_derived_source_scope(self):
        with patch("builtins.__import__", wraps=__import__) as importer:
            view = panel.load_alzayed_direct_voltage_projection(self.root)
            html = panel.render_local_alzayed_direct_voltage(view)
        self.assertFalse(
            any(
                c.args and c.args[0].startswith(("scipy", "numpy", "PIL"))
                for c in importer.call_args_list
            )
        )
        self.assertEqual(len(view["rows"]), 16)
        self.assertEqual(sum(r[-1] == "current_guard" for r in view["rows"]), 5)
        self.assertEqual(len(view["transient"]), 4)
        self.assertEqual(html.count("<polyline"), 4)
        for word in (
            "102,051",
            "23,062",
            "-51.2447",
            "70.4839",
            "0.48155",
            "2.842e-14",
            "1.42090",
            "29.968",
            "21.190",
            "7.089",
            "6.845",
            "64.497",
            "32.934",
            "96.610",
            "21.735",
            "3.523e-08",
            "保护中止",
            "不推断作者错误",
            "不是作者完整速度闭环或硬件复现",
        ):
            self.assertIn(word, html)
        self.assertNotIn(str(self.root), html)
        self.assertNotIn("source.pdf", html)
        self.assertNotIn("<img", html)

    def test_mutated_source_result_receipt_and_code(self):
        for name in ("result.json", "receipt.json"):
            path = self.root / name
            raw = path.read_bytes()
            path.write_bytes(raw[:-1] + b"x")
            with self.assertRaisesRegex(ValueError, "identity"):
                panel.load_alzayed_direct_voltage_projection(self.root)
            path.write_bytes(raw)
        with patch.object(panel, "ENTRY_SHA", "0" * 64):
            with self.assertRaisesRegex(ValueError, "identity"):
                panel.load_alzayed_direct_voltage_projection(self.root)

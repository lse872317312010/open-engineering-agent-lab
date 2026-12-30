"""Zhang IDPCC/QRC private exact projection guards."""

import os
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from tools.workbench import paper_zhang_idpcc_qrc_evidence as panel

FIXTURE = os.environ.get("OEAL_ZHANG_IDPCC_QRC_EVIDENCE_ROOT")


class IDPCCPanelGuards(unittest.TestCase):
    def test_untrusted_mutated_and_linked(self):
        with self.assertRaisesRegex(ValueError, "untrusted"):
            panel.load_zhang_idpcc_qrc_projection("/unused", "0" * 64)
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            path = root / "result.json"
            path.write_bytes(b"bad")
            with self.assertRaisesRegex(ValueError, "identity"):
                panel.checked_json(root, "result.json", "0" * 64, 3)
            p = root / "linked.json"
            p.symlink_to(path)
            with self.assertRaisesRegex(ValueError, "linked"):
                panel.checked_json(root, "linked.json", "0" * 64, 3)


@unittest.skipUnless(FIXTURE, "operator-local exact report absent")
class IDPCCPanelActual(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        for name in ("result.json", "receipt.json"):
            shutil.copyfile(Path(FIXTURE) / name, self.root / name)

    def test_exact_derived_projection(self):
        with patch("builtins.__import__", wraps=__import__) as importer:
            view = panel.load_zhang_idpcc_qrc_projection(self.root)
            html = panel.render_local_zhang_idpcc_qrc(view)
        self.assertFalse(
            any(
                c.args and c.args[0].startswith(("scipy", "numpy", "PIL"))
                for c in importer.call_args_list
            )
        )
        self.assertEqual(len(view["rows"]), 18)
        self.assertEqual(sum(r[-1] == "跟踪失败" for r in view["rows"]), 12)
        self.assertEqual(len(view["poles"]), 10)
        self.assertEqual(len(view["fft"]), 3)
        self.assertEqual(len(view["speed"]), 7)
        self.assertEqual(html.count("<polyline"), 6)
        for word in (
            "216,000",
            "3.355e-10",
            "2.9208",
            "3.0250",
            "3.25",
            "3.1492",
            "极零相消",
            "0.00602",
            "11991",
            "20.954410",
            "35.745860",
            "不指认作者错误",
            "没有作者DDPG权重",
            "跟踪失败",
        ):
            self.assertIn(word, html)
        self.assertNotIn(str(self.root), html)
        self.assertNotIn("source.pdf", html)
        self.assertNotIn("<img", html)

    def test_exact_byte_and_entry_rejection(self):
        for name in ("result.json", "receipt.json"):
            p = self.root / name
            raw = p.read_bytes()
            p.write_bytes(raw[:-1] + b"x")
            with self.assertRaisesRegex(ValueError, "identity"):
                panel.load_zhang_idpcc_qrc_projection(self.root)
            p.write_bytes(raw)
        with patch.object(panel, "ENTRY_SHA", "0" * 64):
            with self.assertRaisesRegex(ValueError, "identity"):
                panel.load_zhang_idpcc_qrc_projection(self.root)

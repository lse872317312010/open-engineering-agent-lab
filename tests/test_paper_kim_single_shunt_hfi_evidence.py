"""Kim exact result projection tests, no source or SciPy required."""

import os
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from tools.workbench import paper_kim_single_shunt_hfi_evidence as panel

FIXTURE = os.environ.get("OEAL_KIM_SINGLE_SHUNT_EVIDENCE_ROOT")


class KimPanelGuards(unittest.TestCase):
    def test_untrusted_source_and_link(self):
        with self.assertRaisesRegex(ValueError, "untrusted"):
            panel.load_kim_single_shunt_hfi_projection("/not/needed", "0" * 64)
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
class KimPanelActual(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        for name in ("result.json", "receipt.json"):
            shutil.copyfile(Path(FIXTURE) / name, self.root / name)

    def test_exact_derived_summary(self):
        with patch("builtins.__import__", wraps=__import__) as importer:
            view = panel.load_kim_single_shunt_hfi_projection(self.root)
            html = panel.render_local_kim_single_shunt_hfi(view)
        self.assertFalse(
            any(
                c.args and c.args[0].startswith(("scipy", "numpy")) for c in importer.call_args_list
            )
        )
        self.assertEqual(len(view["geom"]), 27)
        self.assertEqual(sum(r[-1] == "拒绝" for r in view["geom"]), 9)
        self.assertEqual(len(view["groups"]), 12)
        self.assertEqual(len(view["details"]), 72)
        for word in (
            "1,512",
            "13,896",
            "5.613e-13",
            "addition/subtraction dimensions differ",
            "50.30594",
            "46.131",
            "0.703554",
            "0.072312",
            "0.452775",
            "0.713071",
            "0.150750",
            "0.159471",
            "不推断作者错误",
            "未复现完整无位置闭环或硬件",
        ):
            self.assertIn(word, html)
        self.assertNotIn(str(self.root), html)
        self.assertNotIn("source.pdf", html)
        self.assertNotIn("estimated_abc", html)
        self.assertNotIn("<img", html)

    def test_mutated_receipt_result_and_entry(self):
        for name in ("result.json", "receipt.json"):
            p = self.root / name
            raw = p.read_bytes()
            p.write_bytes(raw[:-1] + b"x")
            with self.assertRaisesRegex(ValueError, "identity"):
                panel.load_kim_single_shunt_hfi_projection(self.root)
            p.write_bytes(raw)
        with patch.object(panel, "ENTRY_SHA", "0" * 64):
            with self.assertRaisesRegex(ValueError, "identity"):
                panel.load_kim_single_shunt_hfi_projection(self.root)

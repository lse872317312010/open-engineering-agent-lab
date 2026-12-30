"""Source-agnostic Liu private panel identity tests."""

import os
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from tools.workbench import paper_liu_angle_learning_evidence as panel

FIXTURE = os.environ.get("OEAL_LIU_ANGLE_EVIDENCE_ROOT")


class LiuPanelGuards(unittest.TestCase):
    def test_untrusted_and_linked(self):
        with self.assertRaisesRegex(ValueError, "untrusted"):
            panel.load_liu_angle_learning_projection("/not/needed", "0" * 64)
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            p = root / "result.json"
            p.write_bytes(b"bad")
            with self.assertRaisesRegex(ValueError, "identity"):
                panel.checked_json(root, "result.json", "0" * 64, 3)
            link = root / "link.json"
            link.symlink_to(p)
            with self.assertRaisesRegex(ValueError, "linked"):
                panel.checked_json(root, "link.json", "0" * 64, 3)


@unittest.skipUnless(FIXTURE, "operator-local reviewed receipt absent")
class LiuPanelActual(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        for name in ("result.json", "receipt.json"):
            shutil.copyfile(Path(FIXTURE) / name, self.root / name)

    def test_exact_projection(self):
        with patch("builtins.__import__", wraps=__import__) as importer:
            view = panel.load_liu_angle_learning_projection(self.root)
            html = panel.render_local_liu_angle_learning(view)
        self.assertFalse(
            any(
                c.args and c.args[0].startswith(("numpy", "scipy", "PIL"))
                for c in importer.call_args_list
            )
        )
        self.assertEqual(len(view["bars"]), 12)
        self.assertEqual(len(view["fft"]), 12)
        self.assertEqual(len(view["conditional"]), 12)
        self.assertEqual(sum(len(x["options"]) for x in view["conditional"]), 96)
        for value in (
            "4,197,402",
            "24个控制字符",
            "11/12",
            "3.39",
            "3.8769",
            "3.8627",
            "6.151%→6.656%",
            "Amplitude (A)",
            "6.667/3.333 Hz",
            "-1788.854",
            "37,500",
            "96个",
            "6.869e-14",
            "发散",
            "非作者 NTSMC/ESO/ILC",
            "核心模块五项校验通过",
        ):
            self.assertIn(value, html)
        self.assertNotIn(str(self.root), html)
        self.assertNotIn("source.pdf", html)
        self.assertNotIn("<img", html)
        self.assertNotIn("<polyline", html)

    def test_mutation_and_core_pin(self):
        for name in ("result.json", "receipt.json"):
            p = self.root / name
            raw = p.read_bytes()
            p.write_bytes(raw[:-1] + b"x")
            with self.assertRaisesRegex(ValueError, "identity"):
                panel.load_liu_angle_learning_projection(self.root)
            p.write_bytes(raw)
        for path in ("benchmarks/liu_angle_learning.py", "src/oeal/models/pmsm.py"):
            with patch.dict(panel.CORE, {path: "0" * 64}):
                with self.assertRaisesRegex(ValueError, "identity"):
                    panel.load_liu_angle_learning_projection(self.root)

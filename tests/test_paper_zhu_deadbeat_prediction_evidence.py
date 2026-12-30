"""Actual private Zhu panel evidence and fail-closed pins."""

import os
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from tools.workbench import paper_zhu_deadbeat_prediction_evidence as panel

FIXTURE = os.environ.get("OEAL_ZHU_PREDICTION_EVIDENCE_ROOT")


class ZhuPanelGuards(unittest.TestCase):
    def test_untrusted_and_linked(self):
        with self.assertRaisesRegex(ValueError, "untrusted"):
            panel.load_zhu_deadbeat_prediction_projection("/not/needed", "0" * 64)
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


@unittest.skipUnless(FIXTURE, "operator-local exact Zhu result and receipt required")
class ZhuPanelActual(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        for name in ("result.json", "receipt.json"):
            shutil.copyfile(Path(FIXTURE) / name, self.root / name)

    def test_exact_projection(self):
        with patch("builtins.__import__", wraps=__import__) as importer:
            view = panel.load_zhu_deadbeat_prediction_projection(self.root)
            html = panel.render_local_zhu_deadbeat_prediction(view)
        self.assertFalse(
            any(
                c.args and c.args[0].startswith(("numpy", "scipy", "PIL"))
                for c in importer.call_args_list
            )
        )
        self.assertEqual(len(view["figures"]), 10)
        self.assertEqual(len(view["native"]), 18)
        self.assertEqual(sum(x["rated_current_exceed_samples"] for x in view["native"]), 1372)
        for value in (
            "18,226,586",
            "33个控制字符",
            "1.5Ts",
            "0.523/0.459",
            "4.612°",
            "图注写3000rpm/0.4Nm",
            "10,800",
            "21,600",
            "1,372",
            "19.242A",
            "45.986A",
            "514次限幅",
            "3.245e-08",
            "1.033700",
            "非作者速度环、Luenberger、PLL或硬件",
            "六项核心依赖校验通过",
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
                panel.load_zhu_deadbeat_prediction_projection(self.root)
            p.write_bytes(raw)
        for path in ("benchmarks/zhu_deadbeat_prediction.py", "src/oeal/models/pmsm.py"):
            with patch.dict(panel.CORE, {path: "0" * 64}):
                with self.assertRaisesRegex(ValueError, "identity"):
                    panel.load_zhu_deadbeat_prediction_projection(self.root)

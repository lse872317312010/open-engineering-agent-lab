"""Private sealed PVVS source step projection."""

import os
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from tools.workbench import paper_lisinski_pvvs_source_step_evidence as panel

FIXTURE = os.environ.get("OEAL_PVVS_STEP_EVIDENCE_ROOT")


class PVVSPanelGuards(unittest.TestCase):
    def test_untrusted_and_linked(self):
        with self.assertRaisesRegex(ValueError, "untrusted"):
            panel.load_lisinski_pvvs_source_step_projection("/not/needed", "0" * 64)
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


@unittest.skipUnless(FIXTURE, "operator-local reviewed PVVS result and receipt required")
class PVVSPanelActual(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        for name in ("result.json", "receipt.json"):
            shutil.copyfile(Path(FIXTURE) / name, self.root / name)

    def test_projection(self):
        with patch("builtins.__import__", wraps=__import__) as importer:
            view = panel.load_lisinski_pvvs_source_step_projection(self.root)
            html = panel.render_local_lisinski_pvvs_source_step(view)
        self.assertFalse(
            any(
                c.args and c.args[0].startswith(("numpy", "scipy", "PIL"))
                for c in importer.call_args_list
            )
        )
        self.assertEqual(len(view["rows"]), 8)
        self.assertFalse(any("trace" in x for x in view["rows"]))
        for value in (
            "23,780,557 B",
            "±2A固定转速",
            "4 A限幅",
            "实际联轴负载惯量未知",
            "0.6–0.9s",
            "仅前5 ms",
            "0.70 ms",
            "0.09/0.15 A",
            "0.300–0.500",
            "0.4152",
            "0.608068A",
            "0.266856A",
            "0.020779A",
            "0.107754A",
            "4.058e-14 A",
            "1.443e-15 rad/s",
            "3.167e-17 rad",
            "不将不同物理单位合并",
            "独立硬件验证未完成",
        ):
            self.assertIn(value, html)
        self.assertNotIn(str(self.root), html)
        self.assertNotIn("article.pdf", html)
        self.assertNotIn("<img", html)

    def test_identity_mismatch(self):
        for name in ("result.json", "receipt.json"):
            p = self.root / name
            raw = p.read_bytes()
            p.write_bytes(raw[:-1] + b"x")
            with self.assertRaisesRegex(ValueError, "identity"):
                panel.load_lisinski_pvvs_source_step_projection(self.root)
            p.write_bytes(raw)
        for name in (
            "benchmarks/lisinski_pvvs_source_step.py",
            "benchmarks/frontier_lisinski_pvvs.py",
        ):
            with patch.dict(panel.CORE, {name: "0" * 64}):
                with self.assertRaisesRegex(ValueError, "identity"):
                    panel.load_lisinski_pvvs_source_step_projection(self.root)

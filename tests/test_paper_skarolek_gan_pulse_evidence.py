"""Exact private GaN panel and source-independent guard tests."""

import os
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from tools.workbench import paper_skarolek_gan_pulse_evidence as panel

FIXTURE = os.environ.get("OEAL_GAN_PULSE_EVIDENCE_ROOT")


class GanPanelGuards(unittest.TestCase):
    def test_untrusted_and_linked(self):
        with self.assertRaisesRegex(ValueError, "untrusted"):
            panel.load_skarolek_gan_pulse_projection("/not/needed", "0" * 64)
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


@unittest.skipUnless(FIXTURE, "operator-local exact GaN result and reviewed receipt required")
class GanPanelActual(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        for name in ("result.json", "receipt.json"):
            shutil.copyfile(Path(FIXTURE) / name, self.root / name)

    def test_exact_projection(self):
        with patch("builtins.__import__", wraps=__import__) as importer:
            view = panel.load_skarolek_gan_pulse_projection(self.root)
            html = panel.render_local_skarolek_gan_pulse(view)
        self.assertFalse(
            any(
                c.args and c.args[0].startswith(("numpy", "scipy", "PIL"))
                for c in importer.call_args_list
            )
        )
        self.assertEqual(len(view["source"]["table"]), 9)
        self.assertEqual(len(view["source"]["lut"]), 11)
        self.assertEqual(len(view["modulation"]["rows"]), 5)
        self.assertEqual(len(view["conditional"]), 7)
        for value in (
            "100 kHz PWM",
            "25 kHz电流采样",
            "10 Hz LUT",
            "2,500",
            "10,000",
            "1.60 W",
            "2.792%",
            "61→57°C",
            "61→55°C",
            "12.152%",
            "618个",
            "31,500",
            "8.052e-14",
            "0.331246",
            "非作者反馈控制",
            "电压矢量非基波比不是THD",
            "七项核心依赖校验通过",
        ):
            self.assertIn(value, html)
        self.assertNotIn(str(self.root), html)
        self.assertNotIn("source.pdf", html)
        self.assertNotIn("<img", html)

    def test_mutation_and_core_pin(self):
        for name in ("result.json", "receipt.json"):
            p = self.root / name
            raw = p.read_bytes()
            p.write_bytes(raw[:-1] + b"x")
            with self.assertRaisesRegex(ValueError, "identity"):
                panel.load_skarolek_gan_pulse_projection(self.root)
            p.write_bytes(raw)
        for path in ("benchmarks/skarolek_gan_pulse.py", "src/oeal/foc.py"):
            with patch.dict(panel.CORE, {path: "0" * 64}):
                with self.assertRaisesRegex(ValueError, "identity"):
                    panel.load_skarolek_gan_pulse_projection(self.root)

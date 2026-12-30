import os
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from tools.workbench import paper_yuan_source_ramp_evidence as panel

FIXTURE = os.environ.get("OEAL_YUAN_SOURCE_RAMP_EVIDENCE_ROOT")


@unittest.skipUnless(FIXTURE, "operator local receipt absent")
class YuanSourceRampPanelTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        for name in ("result.json", "receipt.json"):
            shutil.copyfile(Path(FIXTURE)/name, self.root/name)

    def test_actual_summary_only(self):
        with patch.object(panel.source, "source_image", side_effect=AssertionError("no source")), \
                patch.object(panel.source.native, "run", side_effect=AssertionError("no replay")):
            data = panel.load_yuan_source_ramp_projection(self.root)
            html = panel.render_local_yuan_source_ramp(data)
        for word in ("122.835", "85.271 – 169.600", "153.5ms", "5805", "1.897 – 3.958",
                     "0.000358", "0.113804", "16项", "2px更宽保护未解析", "不推断作者错误"):
            self.assertIn(word, html)
        self.assertEqual(html.count("<circle "), 195*3*2)
        self.assertEqual(html.count("未重现（低于可见区间）"), 6)
        self.assertNotIn(str(self.root), html)
        self.assertNotIn("source.pdf", html)

    def test_reject_mutation_symlink_untrusted(self):
        for name in ("receipt.json", "result.json"):
            p = self.root/name
            raw = p.read_bytes()
            p.write_bytes(raw[:-1]+b"x")
            with self.assertRaisesRegex(ValueError, "identity"):
                panel.load_yuan_source_ramp_projection(self.root)
            p.write_bytes(raw)
        p = self.root/"receipt.json"
        p.unlink()
        p.symlink_to(Path(FIXTURE).resolve()/"receipt.json")
        with self.assertRaisesRegex(ValueError, "linked"):
            panel.load_yuan_source_ramp_projection(self.root)
        with self.assertRaisesRegex(ValueError, "untrusted"):
            panel.load_yuan_source_ramp_projection(self.root, "0"*64)


if __name__ == "__main__":
    unittest.main()

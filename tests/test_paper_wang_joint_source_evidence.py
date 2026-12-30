import os
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from tools.workbench import paper_wang_joint_source_evidence as panel

FIXTURE = os.environ.get("OEAL_WANG_JOINT_EVIDENCE_ROOT")


@unittest.skipUnless(FIXTURE, "local reviewed receipt absent")
class WangJointLocalEvidenceTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        for name in ("receipt.json", "result.json"):
            shutil.copyfile(Path(FIXTURE)/name, self.root/name)

    def test_actual_summary_only(self):
        with patch.object(panel.source, "source_images", side_effect=AssertionError("no PDF")), \
                patch.object(panel.source, "run", side_effect=AssertionError("no run")):
            view = panel.load_wang_joint_source_projection(self.root)
            html = panel.render_local_wang_joint_source(view)
        for word in ("37.34 – 44.92", "43.06 – 50.88", "300 与 400", "311.64 – 316.30",
                     "53.3", "30.9", "不推断作者错误", "未重画原曲线"):
            self.assertIn(word, html)
        self.assertNotIn(str(self.root), html)
        self.assertNotIn("source.pdf", html)
        self.assertNotIn("variants", view["angles"]["14a"])

    def test_reject_mutations_and_symlink(self):
        for name in ("receipt.json", "result.json"):
            path = self.root/name
            raw = path.read_bytes()
            path.write_bytes(raw[:-1]+b"x")
            with self.assertRaisesRegex(ValueError, "identity"):
                panel.load_wang_joint_source_projection(self.root)
            path.write_bytes(raw)
        path = self.root/"receipt.json"
        path.unlink()
        path.symlink_to(Path(FIXTURE).resolve()/"receipt.json")
        with self.assertRaisesRegex(ValueError, "linked"):
            panel.load_wang_joint_source_projection(self.root)
        with self.assertRaisesRegex(ValueError, "untrusted"):
            panel.load_wang_joint_source_projection(self.root, "0"*64)


if __name__ == "__main__":
    unittest.main()

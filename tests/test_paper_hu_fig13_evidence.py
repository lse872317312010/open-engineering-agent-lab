import os
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from tools.workbench import paper_hu_fig13_evidence as panel

FIXTURE = os.environ.get("OEAL_HU_FIG13_EVIDENCE_ROOT")


@unittest.skipUnless(FIXTURE, "operator local receipt absent")
class HuFig13EvidenceTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        for name in ("result.json", "receipt.json"):
            shutil.copyfile(Path(FIXTURE)/name, self.root/name)

    def test_actual_source_summary_only(self):
        with patch.object(panel.source, "source_image", side_effect=AssertionError("no source")), \
                patch.object(panel.source, "native_trials",
                             side_effect=AssertionError("no replay")):
            obj = panel.load_hu_fig13_projection(self.root)
            html = panel.render_local_hu_fig13(obj)
        for word in ("104个", "936种", "1个未解析", "4个存在竞争色簇", "48/52宽", "43/52宽",
                     "1.816 – 2.491", "0.6992", "1376个保持槽", "不是原始 ADC"):
            self.assertIn(word, html)
        self.assertEqual(html.count("<circle "), 208)
        self.assertEqual(html.count("<svg "), 8)
        self.assertNotIn(str(self.root), html)
        self.assertNotIn("source.pdf", html)

    def test_reject_tamper_symlink_untrusted(self):
        for filename in ("result.json", "receipt.json"):
            p = self.root/filename
            raw = p.read_bytes()
            p.write_bytes(raw[:-1]+b"x")
            with self.assertRaisesRegex(ValueError, "identity"):
                panel.load_hu_fig13_projection(self.root)
            p.write_bytes(raw)
        p = self.root/"receipt.json"
        p.unlink()
        p.symlink_to(Path(FIXTURE).resolve()/"receipt.json")
        with self.assertRaisesRegex(ValueError, "linked"):
            panel.load_hu_fig13_projection(self.root)
        with self.assertRaisesRegex(ValueError, "untrusted"):
            panel.load_hu_fig13_projection(self.root, "0"*64)


if __name__ == "__main__":
    unittest.main()

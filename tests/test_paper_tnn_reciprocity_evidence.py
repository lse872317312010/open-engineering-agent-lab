import os
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from tools.workbench import paper_tnn_reciprocity_evidence as panel

FIXTURE = os.environ.get("OEAL_TNN_RECIPROCITY_EVIDENCE_ROOT")


@unittest.skipUnless(FIXTURE, "operator-local summary fixture absent")
class TNNEvidenceTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        (self.root/"ledger").mkdir()
        self.files = ("result.json", "evidence.json", "ledger/"+panel.LEDGER_SHA+".json")
        for name in self.files:
            shutil.copyfile(Path(FIXTURE)/name, self.root/name)

    def test_actual_summary_only(self):
        self.assertFalse((self.root/"streams").exists())
        with patch.object(panel.base, "read_source", side_effect=AssertionError("no raw data")), \
                patch.object(panel.source, "run", side_effect=AssertionError("no replay")):
            view = panel.load_tnn_reciprocity_projection(self.root)
            html = panel.render_local_tnn_reciprocity(view)
        for word in ("63,901", "4.60735", "4.61227", "0.01000002", "0.10000000",
                     "CC BY-SA 4.0", "不是作者 TNN 权重复现", "11.94343090"):
            self.assertIn(word, html)
        for word in (str(self.root), "measures_v2.csv", "streams/", "profile_4.csv"):
            self.assertNotIn(word, html)
        self.assertNotIn("streams", view)

    def test_reject_modified_summary_and_symlink(self):
        for name in self.files:
            file = self.root/name
            raw = file.read_bytes()
            file.write_bytes(raw[:-1]+b" ")
            if file.read_bytes() == raw:
                file.write_bytes(raw[:-1]+b"x")
            with self.assertRaisesRegex(ValueError, "identity"):
                panel.load_tnn_reciprocity_projection(self.root)
            file.write_bytes(raw)
        file = self.root/"result.json"
        file.unlink()
        file.symlink_to(Path(FIXTURE).resolve()/"result.json")
        with self.assertRaisesRegex(ValueError, "linked"):
            panel.load_tnn_reciprocity_projection(self.root)
        with self.assertRaisesRegex(ValueError, "untrusted"):
            panel.load_tnn_reciprocity_projection(self.root, "0"*64)


if __name__ == "__main__":
    unittest.main()

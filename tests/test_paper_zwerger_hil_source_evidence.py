import os
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from tools.workbench import paper_zwerger_hil_source_evidence as panel

FIXTURE = os.environ.get("OEAL_ZWERGER_HIL_EVIDENCE_ROOT")


@unittest.skipUnless(FIXTURE, "operator-local reviewed receipt absent")
class ZwergerHILEvidenceTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        for name in ("receipt.json", "result.json"):
            shutil.copyfile(Path(FIXTURE)/name, self.root/name)

    def test_actual_derived_summary_only(self):
        with patch.object(panel.source, "source_images", side_effect=AssertionError("no source")), \
                patch.object(panel.source, "torque_check",
                             side_effect=AssertionError("no replay")):
            view = panel.load_zwerger_hil_source_projection(self.root)
            html = panel.render_local_zwerger_hil_source(view)
        for word in ("0.402", "0.000", "26.766", "79.3%", "144", "336", "340",
                     "12%", "宽保护下消失", "不推断作者错误"):
            self.assertIn(word, html)
        self.assertEqual(html.count("<svg "), 2)
        self.assertNotIn(str(self.root), html)
        self.assertNotIn("source.pdf", html)

    def test_reject_mutated_linked_untrusted(self):
        for name in ("result.json", "receipt.json"):
            p = self.root/name
            raw = p.read_bytes()
            p.write_bytes(raw[:-1]+b"x")
            with self.assertRaisesRegex(ValueError, "identity"):
                panel.load_zwerger_hil_source_projection(self.root)
            p.write_bytes(raw)
        p = self.root/"receipt.json"
        p.unlink()
        p.symlink_to(Path(FIXTURE).resolve()/"receipt.json")
        with self.assertRaisesRegex(ValueError, "linked"):
            panel.load_zwerger_hil_source_projection(self.root)
        with self.assertRaisesRegex(ValueError, "untrusted"):
            panel.load_zwerger_hil_source_projection(self.root, "0"*64)


if __name__ == "__main__":
    unittest.main()

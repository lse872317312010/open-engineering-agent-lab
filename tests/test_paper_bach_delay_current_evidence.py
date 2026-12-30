import os
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from tools.workbench import paper_bach_delay_current_evidence as panel

FIXTURE = os.environ.get("OEAL_BACH_DELAY_EVIDENCE_ROOT")


@unittest.skipUnless(FIXTURE, "operator-local reviewed receipt absent")
class BachDelayEvidenceTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        for name in ("receipt.json", "result.json"):
            shutil.copyfile(Path(FIXTURE)/name, self.root/name)

    def test_actual_derived_summary_only(self):
        with patch.object(panel.source, "checked_pdf", side_effect=AssertionError("no source")), \
                patch.object(panel.source, "run_case", side_effect=AssertionError("no replay")), \
                patch.object(panel.source, "compile_ratio", side_effect=AssertionError("no model")):
            view = panel.load_bach_delay_current_projection(self.root)
            html = panel.render_local_bach_delay_current(view)
        for word in ("7200", "112", "96", "84", "69", "21.951", "0.435", "5.722", "11.910",
                     "5.460", "9.888", "14.2", "7.3", "不推断作者错误", "增益未知"):
            self.assertIn(word, html)
        self.assertEqual(html.count("<td>恶化</td>"), 2)
        self.assertEqual(html.count("<td>改善</td>"), 2)
        self.assertNotIn(str(self.root), html)
        self.assertNotIn("source.pdf", html)
        self.assertNotIn("<img", html)
        self.assertNotIn("sparse_native_trace", html)

    def test_reject_mutated_linked_untrusted(self):
        for name in ("result.json", "receipt.json"):
            p = self.root/name
            raw = p.read_bytes()
            p.write_bytes(raw[:-1]+b"x")
            with self.assertRaisesRegex(ValueError, "identity"):
                panel.load_bach_delay_current_projection(self.root)
            p.write_bytes(raw)
        p = self.root/"receipt.json"
        p.unlink()
        p.symlink_to(Path(FIXTURE).resolve()/"receipt.json")
        with self.assertRaisesRegex(ValueError, "linked"):
            panel.load_bach_delay_current_projection(self.root)
        with self.assertRaisesRegex(ValueError, "untrusted"):
            panel.load_bach_delay_current_projection(self.root, "0"*64)


if __name__ == "__main__":
    unittest.main()

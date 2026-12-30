import os
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from tools.workbench import paper_hebala_mechanical_period_evidence as panel

FIXTURE = os.environ.get("OEAL_HEBALA_PERIOD_EVIDENCE_ROOT")


@unittest.skipUnless(FIXTURE, "operator-local reviewed receipt absent")
class HebalaPeriodEvidenceTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        for name in ("receipt.json", "result.json"):
            shutil.copyfile(Path(FIXTURE)/name, self.root/name)

    def test_actual_derived_summary_only(self):
        with patch.object(panel.source, "source_image", side_effect=AssertionError("no source")), \
                patch.object(panel.source, "source_guard",
                             side_effect=AssertionError("no image")), \
                patch.object(panel.source, "run", side_effect=AssertionError("no replay")):
            view = panel.load_hebala_mechanical_period_projection(self.root)
            html = panel.render_local_hebala_mechanical_period(view)
        for word in ("2.870", "1.033", "6.816", "2.364", "10.022", "4.404", "0.567",
                     "三角不等式", "版本3", "不是硬件实测", "未独立重放"):
            self.assertIn(word, html)
        self.assertEqual(html.count("<tr>"), 21)
        self.assertNotIn(str(self.root), html)
        self.assertNotIn("source.pdf", html)
        self.assertNotIn("<img", html)

    def test_reject_mutated_linked_untrusted(self):
        for name in ("result.json", "receipt.json"):
            p = self.root/name
            raw = p.read_bytes()
            p.write_bytes(raw[:-1]+b"x")
            with self.assertRaisesRegex(ValueError, "identity"):
                panel.load_hebala_mechanical_period_projection(self.root)
            p.write_bytes(raw)
        p = self.root/"receipt.json"
        p.unlink()
        p.symlink_to(Path(FIXTURE).resolve()/"receipt.json")
        with self.assertRaisesRegex(ValueError, "linked"):
            panel.load_hebala_mechanical_period_projection(self.root)
        with self.assertRaisesRegex(ValueError, "untrusted"):
            panel.load_hebala_mechanical_period_projection(self.root, "0"*64)


if __name__ == "__main__":
    unittest.main()

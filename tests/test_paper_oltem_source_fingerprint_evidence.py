import os
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from tools.workbench import paper_oltem_source_fingerprint_evidence as panel

FIXTURE = os.environ.get("OEAL_OLTEM_FINGERPRINT_EVIDENCE_ROOT")


@unittest.skipUnless(FIXTURE, "operator-local reviewed receipt absent")
class OLTEMFingerprintEvidenceTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        for name in ("receipt.json", "result.json"):
            shutil.copyfile(Path(FIXTURE)/name, self.root/name)

    def test_actual_derived_summary_only(self):
        with patch.object(panel.source, "source_image", side_effect=AssertionError("no source")), \
                patch.object(panel.source, "fingerprints",
                             side_effect=AssertionError("no replay")), \
                patch.object(panel.source, "run", side_effect=AssertionError("no dataset")):
            view = panel.load_oltem_source_fingerprint_projection(self.root)
            html = panel.render_local_oltem_source_fingerprint(view)
        for word in ("60/62/74", "63,904", "63,901", "4.865", "7.199", "10.400",
                     "21.228", "21.273", "3.63", "3.77", "不是作者元数据", "不能公平直接比较"):
            self.assertIn(word, html)
        self.assertEqual(html.count("27/27"), 7)
        self.assertNotIn(str(self.root), html)
        self.assertNotIn("source.pdf", html)
        self.assertNotIn("measures_v2.csv", html)
        self.assertNotIn("<img", html)

    def test_reject_mutated_linked_untrusted(self):
        for name in ("result.json", "receipt.json"):
            p = self.root/name
            raw = p.read_bytes()
            p.write_bytes(raw[:-1]+b"x")
            with self.assertRaisesRegex(ValueError, "identity"):
                panel.load_oltem_source_fingerprint_projection(self.root)
            p.write_bytes(raw)
        p = self.root/"receipt.json"
        p.unlink()
        p.symlink_to(Path(FIXTURE).resolve()/"receipt.json")
        with self.assertRaisesRegex(ValueError, "linked"):
            panel.load_oltem_source_fingerprint_projection(self.root)
        with self.assertRaisesRegex(ValueError, "untrusted"):
            panel.load_oltem_source_fingerprint_projection(self.root, "0"*64)


if __name__ == "__main__":
    unittest.main()

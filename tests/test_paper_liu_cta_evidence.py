import os
import shutil
import tempfile
import unittest
from pathlib import Path

from tools.workbench import paper_liu_cta_evidence as p


class LiuCtaEvidenceTests(unittest.TestCase):
    def test_pins_and_json(self):
        self.assertEqual(len(p.CASES), 4)
        with self.assertRaisesRegex(ValueError, "untrusted"):
            p.load_liu_cta_projection(Path("."), "0" * 64)
        with self.assertRaisesRegex(ValueError, "duplicate"):
            p._json(b'{"a":1,"a":2}')
        with self.assertRaisesRegex(ValueError, "noncanonical"):
            p._json(b'{"a":1}')

    @unittest.skipUnless(
        os.environ.get("OEAL_LIU_CTA_EVIDENCE_ROOT"), "exact complete receipt absent"
    )
    def test_actual_projection_and_tamper(self):
        root = Path(os.environ["OEAL_LIU_CTA_EVIDENCE_ROOT"])
        data = p.load_liu_cta_projection(root)
        self.assertEqual(data["native_ticks"], 8_000_000)
        self.assertEqual(sum(x["rows"] for x in data["table"]), 2972)
        html = p.render_page(data)
        self.assertEqual(html, p.render_page(p.load_liu_cta_projection(root)))
        self.assertIn(p.RECEIPT_SHA, html)
        self.assertIn(p.source.PDF_SHA, html)
        self.assertIn("800 万", html)
        self.assertIn("10.20344", html)
        self.assertIn("0.62167", html)
        self.assertIn("未连线/未插值", html)
        self.assertNotIn(str(root), html)
        self.assertNotIn("<polyline", html)
        self.assertNotIn("<script", html)
        self.assertGreater(html.count("<circle"), 2972)
        self.assertIn("未重新执行原生仿真", html)
        with tempfile.TemporaryDirectory() as temp:
            stage = Path(temp) / "data"
            shutil.copytree(root, stage)
            r = stage / "modified.json"
            r.write_bytes(r.read_bytes() + b"\n")
            with self.assertRaisesRegex(ValueError, "branch record hash"):
                p.load_liu_cta_projection(stage)
            r.unlink()
            r.symlink_to(root / "modified.json")
            with self.assertRaisesRegex(ValueError, "linked"):
                p.load_liu_cta_projection(stage)


if __name__ == "__main__":
    unittest.main()

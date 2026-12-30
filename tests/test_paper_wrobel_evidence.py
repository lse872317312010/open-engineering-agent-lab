import os
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from tools.workbench import paper_wrobel_evidence as p


class WrobelEvidenceTests(unittest.TestCase):
    def test_pins_and_json(self):
        self.assertEqual(sum(p.COUNTS.values()), 6440)
        self.assertEqual(sum(n == 2000 for n in p.COUNTS.values()), 3)
        with self.assertRaisesRegex(ValueError, "untrusted"):
            p.load_wrobel_projection(Path("."), "0" * 64)
        with self.assertRaisesRegex(ValueError, "duplicate"):
            p._canonical(b'{"a":1,"a":2}')
        with self.assertRaisesRegex(ValueError, "noncanonical"):
            p._canonical(b'{"a":1}')

    @unittest.skipUnless(os.environ.get("OEAL_WROBEL_EVIDENCE_ROOT"), "exact receipt absent")
    def test_actual_projection_and_tamper(self):
        root = Path(os.environ["OEAL_WROBEL_EVIDENCE_ROOT"]).resolve()
        with (
            patch.object(p.source, "simulate", side_effect=AssertionError("no runtime replay")),
            patch.object(p.source, "run", side_effect=AssertionError("no runtime replay")),
        ):
            data = p.load_wrobel_projection(root)
            self.assertEqual(sum(len(x) for x in data["traces"].values()), 6440)
            self.assertEqual(sum(x["failure"] is not None for x in data["summaries"].values()), 5)
            html = p.render_page(data)
            self.assertEqual(html, p.render_page(p.load_wrobel_projection(root)))
        for marker in (
            p.RECEIPT_SHA,
            p.RESULT_SHA,
            p.ENTRY_SHA,
            p.source.PDF_SHA,
            "6,440",
            "5 个经独立 LP",
            "42 ms",
            "0.0144414",
            "0.1935 / 0.1760",
            "未连线/未插值",
            "未披露原文 Q/R",
        ):
            self.assertIn(marker, html)
        self.assertEqual(html.count("<svg "), 8)
        self.assertGreaterEqual(html.count("<circle"), 6440 * 3)
        for marker in (str(root), "<script", "<polyline"):
            self.assertNotIn(marker, html)
        with tempfile.TemporaryDirectory() as temp:
            stage = Path(temp) / "data"
            shutil.copytree(root, stage)
            r = stage / "result.json"
            r.write_bytes(r.read_bytes() + b"\n")
            with self.assertRaisesRegex(ValueError, "result SHA/size"):
                p.load_wrobel_projection(stage)
            r.unlink()
            r.symlink_to(root / "result.json")
            with self.assertRaisesRegex(ValueError, "linked"):
                p.load_wrobel_projection(stage)
            r.unlink()
            shutil.copyfile(root / "result.json", r)
            rr = stage / "receipt.json"
            rr.write_bytes(rr.read_bytes() + b"\n")
            with self.assertRaisesRegex(ValueError, "receipt SHA"):
                p.load_wrobel_projection(stage)


if __name__ == "__main__":
    unittest.main()

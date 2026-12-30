import os
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from tools.workbench import paper_wang_rst_fig15_evidence as p


class WangRstEvidenceTests(unittest.TestCase):
    def test_pins_and_json(self):
        self.assertEqual(len(p.CASES), 8)
        with self.assertRaisesRegex(ValueError, "untrusted"):
            p.load_wang_rst_fig15_projection(Path("."), "0" * 64)
        with self.assertRaisesRegex(ValueError, "duplicate"):
            p.canonical(b'{"a":1,"a":2}')
        with self.assertRaisesRegex(ValueError, "noncanonical"):
            p.canonical(b'{"a":1}')

    @unittest.skipUnless(os.environ.get("OEAL_WANG_RST_EVIDENCE_ROOT"), "exact receipt absent")
    def test_actual_projection_and_tamper(self):
        root = Path(os.environ["OEAL_WANG_RST_EVIDENCE_ROOT"]).resolve()
        with (
            patch.object(p.source, "run", side_effect=AssertionError("no replay")),
            patch.object(p.source, "run_case", side_effect=AssertionError("no replay")),
            patch.object(
                p.source, "figure_apertures", side_effect=AssertionError("no source render")
            ),
        ):
            data = p.load_wang_rst_fig15_projection(root)
            self.assertEqual(sum(len(v) for v in data["series"].values()), 8000)
            html = p.render_page(data)
            self.assertEqual(html, p.render_page(p.load_wang_rst_fig15_projection(root)))
        for marker in (
            p.RECEIPT_SHA,
            p.RESULT_SHA,
            p.ENTRY_SHA,
            p.source.PDF_SHA,
            "8,000",
            "0.081",
            "1.529",
            "24/21",
            "5/5→5/5",
            "1/5→3/5",
            "未连线/未插值",
            "不是源文给定值",
        ):
            self.assertIn(marker, html)
        self.assertEqual(html.count("<svg "), 5)
        self.assertEqual(html.count("<circle"), 18000)
        for marker in (str(root), "<script", "<polyline", "<img"):
            self.assertNotIn(marker, html)
        with tempfile.TemporaryDirectory() as temp:
            stage = Path(temp) / "data"
            shutil.copytree(root, stage)
            r = stage / "result.json"
            raw = r.read_bytes()
            r.write_bytes(raw[:-1] + b" ")
            with self.assertRaisesRegex(ValueError, "result SHA/size"):
                p.load_wang_rst_fig15_projection(stage)
            r.unlink()
            r.symlink_to(root / "result.json")
            with self.assertRaisesRegex(ValueError, "linked"):
                p.load_wang_rst_fig15_projection(stage)
            r.unlink()
            shutil.copyfile(root / "result.json", r)
            rr = stage / "receipt.json"
            rr.write_bytes(rr.read_bytes() + b"\n")
            with self.assertRaisesRegex(ValueError, "receipt SHA"):
                p.load_wang_rst_fig15_projection(stage)


if __name__ == "__main__":
    unittest.main()

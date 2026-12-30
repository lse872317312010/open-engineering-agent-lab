import os
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from tools.workbench import paper_gier_fig16_evidence as p


class GierFig16EvidenceTests(unittest.TestCase):
    def test_pins_and_json(self):
        self.assertEqual(len(p.CASES), 3)
        with self.assertRaisesRegex(ValueError, "untrusted"):
            p.load_gier_fig16_projection(Path("."), "0" * 64)
        with self.assertRaisesRegex(ValueError, "duplicate"):
            p._canonical(b'{"a":1,"a":2}')
        with self.assertRaisesRegex(ValueError, "noncanonical"):
            p._canonical(b'{"a":1}')

    @unittest.skipUnless(os.environ.get("OEAL_GIER_FIG16_EVIDENCE_ROOT"), "exact receipt absent")
    def test_actual_projection_and_tamper(self):
        root = Path(os.environ["OEAL_GIER_FIG16_EVIDENCE_ROOT"]).resolve()
        with (
            patch.object(p.source, "run", side_effect=AssertionError("no replay")),
            patch.object(p.source, "run_case", side_effect=AssertionError("no replay")),
            patch.object(
                p.source, "bound_sources", side_effect=AssertionError("no raw source reload")
            ),
        ):
            data = p.load_gier_fig16_projection(root)
            self.assertEqual(sum(a["ticks"] for a in data["summaries"].values()), 306795)
            self.assertEqual(sum(len(x) for x in data["series"].values()), 753)
            html = p.render_page(data)
            self.assertEqual(html, p.render_page(p.load_gier_fig16_projection(root)))
        for marker in (
            p.RECEIPT_SHA,
            p.RESULT_SHA,
            p.ENTRY_SHA,
            p.source.PDF_SHA,
            "306,795",
            "10755",
            "753",
            "93.1505",
            "-3.19128",
            "0.139746",
            "未连线/未插值",
        ):
            self.assertIn(marker, html)
        self.assertEqual(html.count("<svg "), 4)
        self.assertEqual(html.count("<circle"), 753 * 4)
        for marker in (str(root), "<script", "<polyline", "<img"):
            self.assertNotIn(marker, html)
        with tempfile.TemporaryDirectory() as temp:
            stage = Path(temp) / "data"
            shutil.copytree(root, stage)
            r = stage / "result.json"
            raw = r.read_bytes()
            r.write_bytes(raw[:-1] + b" ")
            with self.assertRaisesRegex(ValueError, "result SHA/size"):
                p.load_gier_fig16_projection(stage)
            r.unlink()
            r.symlink_to(root / "result.json")
            with self.assertRaisesRegex(ValueError, "linked"):
                p.load_gier_fig16_projection(stage)
            r.unlink()
            shutil.copyfile(root / "result.json", r)
            rr = stage / "receipt.json"
            rr.write_bytes(rr.read_bytes() + b"\n")
            with self.assertRaisesRegex(ValueError, "receipt SHA"):
                p.load_gier_fig16_projection(stage)


if __name__ == "__main__":
    unittest.main()

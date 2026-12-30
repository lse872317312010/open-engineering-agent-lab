import os
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from tools.workbench import paper_mtpa_standstill_evidence as p


class MtpaStandstillEvidenceTests(unittest.TestCase):
    def test_pins_and_canonical(self):
        self.assertEqual(len(p.CASES), 8)
        with self.assertRaisesRegex(ValueError, "untrusted"):
            p.load_mtpa_standstill_projection(Path("."), "0" * 64)
        with self.assertRaisesRegex(ValueError, "duplicate"):
            p.canonical(b'{"a":1,"a":2}')
        with self.assertRaisesRegex(ValueError, "noncanonical"):
            p.canonical(b'{"a":1}')

    @unittest.skipUnless(os.environ.get("OEAL_MTPA_EVIDENCE_ROOT"), "exact receipt absent")
    def test_actual_projection_and_tamper(self):
        root = Path(os.environ["OEAL_MTPA_EVIDENCE_ROOT"]).resolve()
        with (
            patch.object(p.source, "run", side_effect=AssertionError("no replay")),
            patch.object(p.source, "scenario", side_effect=AssertionError("no replay")),
            patch.object(p.source, "ink_voltage", side_effect=AssertionError("no render source")),
        ):
            data = p.load_mtpa_standstill_projection(root)
            self.assertEqual(sum(x["ticks"] for x in data["summaries"].values()), 462000)
            self.assertEqual(sum(len(v) for v in data["series"].values()), 2813)
            html = p.render_page(data)
            self.assertEqual(html, p.render_page(p.load_mtpa_standstill_projection(root)))
        for marker in (
            p.RECEIPT_SHA,
            p.RESULT_SHA,
            p.ENTRY_SHA,
            p.source.PDF_SHA,
            "450,000",
            "12,000",
            "2,813",
            "-3.832",
            "0.976",
            "-2.656",
            "38.4771",
            "15.399",
            "26.282",
            "26.24000",
            "未连线/未插值",
        ):
            self.assertIn(marker, html)
        self.assertEqual(html.count("<svg "), 4)
        self.assertEqual(html.count("<circle"), 2813 * 2)
        for marker in (str(root), "<script", "<polyline"):
            self.assertNotIn(marker, html)
        with tempfile.TemporaryDirectory() as temp:
            stage = Path(temp) / "data"
            shutil.copytree(root, stage)
            r = stage / "result.json"
            r.write_bytes(r.read_bytes() + b"\n")
            with self.assertRaisesRegex(ValueError, "result SHA/size"):
                p.load_mtpa_standstill_projection(stage)
            r.unlink()
            r.symlink_to(root / "result.json")
            with self.assertRaisesRegex(ValueError, "linked"):
                p.load_mtpa_standstill_projection(stage)
            r.unlink()
            shutil.copyfile(root / "result.json", r)
            rr = stage / "receipt.json"
            rr.write_bytes(rr.read_bytes() + b"\n")
            with self.assertRaisesRegex(ValueError, "receipt SHA"):
                p.load_mtpa_standstill_projection(stage)


if __name__ == "__main__":
    unittest.main()

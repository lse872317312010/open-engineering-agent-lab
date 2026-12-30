import hashlib
import os
import tempfile
import unittest
from pathlib import Path

from benchmarks.paper_inventory import classic_inventory
from tools.workbench import paper_singer_input_shaping_evidence as m

ROW = next(r for r in classic_inventory()[0] if r["id"] == "7.5")


class SingerPanelTests(unittest.TestCase):
    def test_wrong_identity_before_read(self):
        with self.assertRaises(ValueError):
            m.load_singer_input_shaping_projection("/missing", "0" * 64, ROW)
        for row in (dict(ROW, id="7.4"), dict(ROW, source_status="exact_pdf_verified")):
            with self.assertRaises(ValueError):
                m.load_singer_input_shaping_projection("/missing", m.RESULT_SHA, row)

    @unittest.skipUnless(os.getenv("OEAL_SINGER_SHAPING_RESULT"), "operator exact result absent")
    def test_actual_aggregate(self):
        path = Path(os.environ["OEAL_SINGER_SHAPING_RESULT"])
        p = m.load_singer_input_shaping_projection(path, m.RESULT_SHA, ROW)
        html = m.render_local_singer_input_shaping(p)
        self.assertEqual(html, m.render_local_singer_input_shaping(p))
        for token in (
            "5409",
            "12175",
            "0.746–1.266",
            "HTTP 429",
            "HTTP 405",
            "25 倍",
            "1ms",
            "未取得",
            "硬件验收尚未评价",
        ):
            self.assertIn(token, html)
        for forbidden in (str(path), "/workspace/", "/home/", "file://", "<script", "data:image"):
            self.assertNotIn(forbidden, html)
        with tempfile.TemporaryDirectory() as t:
            q = Path(t) / "wrong.json"
            bad = path.read_bytes().replace(
                b'"hardware_acceptance": false', b'"hardware_acceptance": true'
            )
            q.write_bytes(bad)
            with self.assertRaises(ValueError):
                m.load_singer_input_shaping_projection(q, m.RESULT_SHA, ROW)
            with self.assertRaises(ValueError):
                m.load_singer_input_shaping_projection(q, hashlib.sha256(bad).hexdigest(), ROW)
            link = Path(t) / "link.json"
            link.symlink_to(path.resolve())
            with self.assertRaises(ValueError):
                m.load_singer_input_shaping_projection(link, m.RESULT_SHA, ROW)

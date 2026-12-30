"""Private Pozo canonical row, result/source digest and inert HTML panel."""

import os
import tempfile
import unittest
from pathlib import Path

from oeal.paper_experiments import load_manifest
from tools.workbench import paper_pozo_clock_bound_evidence as e


class PozoClockPanel(unittest.TestCase):
    def test_bad_hash_and_row(self):
        with self.assertRaisesRegex(ValueError, "reviewed Pozo clock"):
            e.load_pozo_clock_bound_projection("/missing", "0" * 64, "/missing", {})
        with self.assertRaisesRegex(ValueError, "canonical Pozo"):
            e.load_pozo_clock_bound_projection("/missing", e.RESULT_SHA, "/missing", {})

    @unittest.skipUnless(
        os.getenv("OEAL_POZO_PDF") and os.getenv("OEAL_POZO_RESULT"),
        "exact private source and result",
    )
    def test_actual(self):
        row = next(q for q in load_manifest()["entries"] if q["doi"] == e.DOI)
        pdf = Path(os.environ["OEAL_POZO_PDF"]).resolve()
        result = Path(os.environ["OEAL_POZO_RESULT"]).resolve()
        r = e.load_pozo_clock_bound_projection(result, e.RESULT_SHA, pdf, row)
        h = e.render_local_pozo_clock_bound(r)
        for token in (
            "78/78",
            "32个条件中20个",
            "13.68553",
            "−105°",
            "−75°",
            "图2栅格未提取",
            "旧72轨迹未重跑",
        ):
            self.assertIn(token, h)
        for token in ("<script", "base64", "<img", str(pdf), str(result), "center_y_pt"):
            self.assertNotIn(token, h)
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "changed.json"
            raw = bytearray(result.read_bytes())
            raw[100] ^= 1
            p.write_bytes(raw)
            with self.assertRaisesRegex(ValueError, "digest differs"):
                e.load_pozo_clock_bound_projection(p, e.RESULT_SHA, pdf, row)
            p = Path(tmp) / "changed.pdf"
            raw = bytearray(pdf.read_bytes())
            raw[100] ^= 1
            p.write_bytes(raw)
            with self.assertRaisesRegex(ValueError, "PDF digest differs"):
                e.load_pozo_clock_bound_projection(result, e.RESULT_SHA, p, row)

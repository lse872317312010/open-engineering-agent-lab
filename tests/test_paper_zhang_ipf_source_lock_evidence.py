"""Historical fixed24 identity, source/erratum/result tamper guards."""

import os
import tempfile
import unittest
from pathlib import Path

from benchmarks.paper_inventory import inventory
from tools.workbench import paper_zhang_ipf_source_lock_evidence as e


def row():
    return next(q for q in inventory()[0] if q["doi"] == e.DOI)


class ZhangIPFPanel(unittest.TestCase):
    def test_wrong_historical_row_and_hash(self):
        r = row()
        self.assertEqual(r["in_fixed_24"], 1)
        with self.assertRaises(ValueError):
            e.load_zhang_ipf_source_lock_projection("missing", "0" * 64, "a", "b", r)
        for k, v in (
            ("doi", "10.3390/electronics15163510"),
            ("hardware", "verified"),
            ("in_fixed_24", 0),
        ):
            with self.assertRaises(ValueError):
                e.load_zhang_ipf_source_lock_projection(
                    "missing", e.RESULT_SHA, "a", "b", dict(r, **{k: v})
                )

    @unittest.skipUnless(
        all(
            os.getenv(k)
            for k in ("OEAL_ZHANG_IPF_PDF", "OEAL_ZHANG_IPF_CORRECTION", "OEAL_ZHANG_IPF_RESULT")
        ),
        "exact local inputs",
    )
    def test_actual_and_tamper(self):
        pdf, correction, result = (
            Path(os.environ[k])
            for k in ("OEAL_ZHANG_IPF_PDF", "OEAL_ZHANG_IPF_CORRECTION", "OEAL_ZHANG_IPF_RESULT")
        )
        args = (result, e.RESULT_SHA, pdf, correction, row())
        h = e.render_local_zhang_ipf_source_lock(e.load_zhang_ipf_source_lock_projection(*args))
        self.assertEqual(
            h, e.render_local_zhang_ipf_source_lock(e.load_zhang_ipf_source_lock_projection(*args))
        )
        for t in (
            "726控制周期",
            "7260积分步",
            "1.521523052",
            "2026-12-18",
            "明确拒绝",
            "固定24",
            "620",
        ):
            self.assertIn(t, h)
        for t in ("<script", "<img", "<svg", "base64,", str(pdf), str(correction), str(result)):
            self.assertNotIn(t, h)
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "tampered"
            for i, orig in ((0, result), (2, pdf), (3, correction)):
                pristine = orig.read_bytes()
                raw = bytearray(pristine)
                raw[len(raw) // 2] ^= 1
                p.write_bytes(raw)
                bad = list(args)
                bad[i] = p
                with self.assertRaises(ValueError):
                    e.load_zhang_ipf_source_lock_projection(*bad)
                p.unlink()
                p.symlink_to(orig.absolute())
                with self.assertRaises(ValueError):
                    e.load_zhang_ipf_source_lock_projection(*bad)
                p.unlink()
                self.assertEqual(orig.read_bytes(), pristine)

import os
import tempfile
import unittest
from pathlib import Path

from oeal.paper_experiments import catalog
from tools.workbench import paper_lo_dpcc_source_lock_evidence as e


class LoPanel(unittest.TestCase):
    def test_identity(self):
        row = catalog(doi=e.DOI)["entries"][0]
        for bad, sha in (
            (row, "0" * 64),
            (dict(row, scientific_acceptance="verified"), e.RESULT_SHA),
        ):
            with self.assertRaises(ValueError):
                e.load_lo_dpcc_source_lock_projection("/missing", sha, "/missing", bad)

    @unittest.skipUnless(
        os.getenv("OEAL_LO_DPCC_PDF") and os.getenv("OEAL_LO_DPCC_RESULT"), "exact private sources"
    )
    def test_actual(self):
        pdf = Path(os.environ["OEAL_LO_DPCC_PDF"])
        result = Path(os.environ["OEAL_LO_DPCC_RESULT"])
        args = [result, e.RESULT_SHA, pdf, catalog(doi=e.DOI)["entries"][0]]
        h = e.render_local_lo_dpcc_source_lock(e.load_lo_dpcc_source_lock_projection(*args))
        self.assertEqual(
            h, e.render_local_lo_dpcc_source_lock(e.load_lo_dpcc_source_lock_projection(*args))
        )
        for t in (
            "24个100µs",
            "192 RK4",
            "4.448495",
            "0.762974479",
            "0.184893",
            "1.767811",
            "14.81006",
            "13.85641",
            "不认定作者错误",
        ):
            self.assertIn(t, h)
        for t in ("<script", "<img", "<svg", "base64,", str(pdf), str(result)):
            self.assertNotIn(t, h)
        with tempfile.TemporaryDirectory() as tmp:
            for i, orig in ((0, result), (2, pdf)):
                pristine = orig.read_bytes()
                p = Path(tmp) / "copy"
                b = bytearray(pristine)
                b[len(b) // 2] ^= 1
                with p.open("xb") as f:
                    f.write(b)
                bad = args.copy()
                bad[i] = p
                with self.assertRaises(ValueError):
                    e.load_lo_dpcc_source_lock_projection(*bad)
                p.unlink()
                p.symlink_to(orig.absolute())
                with self.assertRaises(ValueError):
                    e.load_lo_dpcc_source_lock_projection(*bad)
                p.unlink()
                self.assertEqual(orig.read_bytes(), pristine)

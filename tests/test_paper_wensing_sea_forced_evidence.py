import hashlib
import os
import tempfile
import unittest
from pathlib import Path

from benchmarks.paper_inventory import classic_inventory
from oeal.paper_experiments import catalog
from tools.workbench.paper_wensing_sea_forced_evidence import (
    DOI,
    RESULT_SHA,
    load_wensing_sea_forced_projection,
    render_local_wensing_sea_forced,
)

ROW = next(r for r in classic_inventory()[0] if r["id"] == "8.2")
CAT = catalog(doi=DOI)["entries"][0]
RESULT = os.environ.get("OEAL_WENSING_SEA_RESULT")
PDF = os.environ.get("OEAL_WENSING_SEA_PDF")


class WensingSeaPanelTest(unittest.TestCase):
    def test_wrong_identity(self):
        for row, cat in (
            (dict(ROW, hardware_gate="verified"), CAT),
            (ROW, dict(CAT, scientific_acceptance="verified")),
        ):
            with self.assertRaises(ValueError):
                load_wensing_sea_forced_projection("/missing", RESULT_SHA, "/missing", row, cat)
        with self.assertRaises(ValueError):
            load_wensing_sea_forced_projection("/missing", "0" * 64, "/missing", ROW, CAT)

    @unittest.skipUnless(RESULT and PDF, "exact local source/result required")
    def test_actual(self):
        args = (RESULT, RESULT_SHA, PDF, ROW, CAT)
        h = render_local_wensing_sea_forced(load_wensing_sea_forced_projection(*args))
        self.assertEqual(
            h, render_local_wensing_sea_forced(load_wensing_sea_forced_projection(*args))
        )
        for token in (
            "Fig.3",
            "Fig.11",
            "Fig.13–15",
            "13.47421",
            "79.88062",
            "20.14220",
            "37318",
            "9.64562/19.33269",
            "0.232245",
            "1.3052e-06",
            "能量守恒不足以证明端口正确",
            "非作者错误结论",
        ):
            self.assertIn(token, h)
        for token in (RESULT, PDF, "<img", "<svg", "<script", "base64,", ".pdf"):
            self.assertNotIn(token, h)

    @unittest.skipUnless(RESULT and PDF, "exact local source/result required")
    def test_mutation_alias(self):
        with tempfile.TemporaryDirectory() as tmp:
            for orig, is_pdf in ((PDF, True), (RESULT, False)):
                p = Path(tmp) / ("source-mutated.pdf" if is_pdf else "result-mutated.json")
                pristine = hashlib.sha256(Path(orig).read_bytes()).hexdigest()
                b = bytearray(Path(orig).read_bytes())
                b[len(b) // 2] ^= 1
                with p.open("xb") as f:
                    f.write(b)
                args = (
                    (RESULT, RESULT_SHA, p, ROW, CAT) if is_pdf else (p, RESULT_SHA, PDF, ROW, CAT)
                )
                with self.assertRaises(ValueError):
                    load_wensing_sea_forced_projection(*args)
                p.unlink()
                p.symlink_to(Path(orig).absolute())
                with self.assertRaises(ValueError):
                    load_wensing_sea_forced_projection(*args)
                p.unlink()
                self.assertEqual(hashlib.sha256(Path(orig).read_bytes()).hexdigest(), pristine)

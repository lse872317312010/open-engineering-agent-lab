import os
import tempfile
import unittest
from pathlib import Path

from benchmarks.paper_inventory import classic_inventory
from oeal.paper_experiments import catalog
from tools.workbench.paper_experiments import render_catalog
from tools.workbench.paper_ichikawa_fig5_delay_evidence import (
    DOI,
    RESULT_SHA,
    load_ichikawa_fig5_projection,
    render_local_ichikawa_fig5,
)

ROW = next(r for r in classic_inventory()[0] if r["id"] == "3.3")
CAT = catalog(doi=DOI)["entries"][0]
RESULT = os.environ.get("OEAL_ICHIKAWA_FIG5_RESULT")
PDF = os.environ.get("OEAL_ICHIKAWA_FIG5_PDF")


class IchikawaFig5PanelTest(unittest.TestCase):
    def test_standalone_render_requires_exact_artifact(self):
        with tempfile.TemporaryDirectory() as tmp:
            missing = Path(tmp) / "missing.json"
            with self.assertRaisesRegex(ValueError, "linked, escaped or missing evidence file"):
                render_catalog(catalog(), include_historical=True,
                               ichikawa_fig5_evidence=(missing, RESULT_SHA, missing))

    @unittest.skipUnless(RESULT and PDF, "exact local source/result required")
    def test_standalone_render_actual(self):
        page = render_catalog(catalog(), include_historical=True,
                              ichikawa_fig5_evidence=(RESULT, RESULT_SHA, PDF))
        self.assertIn("2.02886ms", page)
        self.assertIn("151", page)
        self.assertNotIn(str(Path(PDF).absolute()), page)

    def test_wrong_identity(self):
        for row, cat in (
            (dict(ROW, hardware_gate="verified"), CAT),
            (ROW, dict(CAT, scientific_acceptance="verified")),
        ):
            with self.assertRaises(ValueError):
                load_ichikawa_fig5_projection("/missing", RESULT_SHA, "/missing", row, cat)
        with self.assertRaises(ValueError):
            load_ichikawa_fig5_projection("/missing", "0" * 64, "/missing", ROW, CAT)

    @unittest.skipUnless(RESULT and PDF, "exact local source/result required")
    def test_actual(self):
        args = (RESULT, RESULT_SHA, PDF, ROW, CAT)
        h = render_local_ichikawa_fig5(load_ichikawa_fig5_projection(*args))
        self.assertEqual(h, render_local_ichikawa_fig5(load_ichikawa_fig5_projection(*args)))
        for token in (
            "Fig.4",
            "Fig.6/7/10",
            "Fig.8/9",
            "Fig.11",
            "2.02886ms",
            "62…65.5",
            "0/6",
            "3384",
            "200rpm",
            "正号 10 拍逐窗口留出 5/5",
            "1.98952e-13",
            "不是实际源时延估计",
        ):
            self.assertIn(token, h)
        self.assertEqual(h.count("无公共偏差（失败）"), 6)
        for token in (RESULT, PDF, "<img", "<svg", "<script", "base64,", ".pdf"):
            self.assertNotIn(token, h)

    @unittest.skipUnless(RESULT and PDF, "exact local source/result required")
    def test_mutation_alias(self):
        with tempfile.TemporaryDirectory() as tmp:
            for orig, is_pdf in ((PDF, True), (RESULT, False)):
                p = Path(tmp) / ("source-mutated.pdf" if is_pdf else "result-mutated.json")
                pristine = Path(orig).read_bytes()
                b = bytearray(Path(orig).read_bytes())
                b[len(b) // 2] ^= 1
                p.write_bytes(b)
                args = (
                    (RESULT, RESULT_SHA, p, ROW, CAT) if is_pdf else (p, RESULT_SHA, PDF, ROW, CAT)
                )
                with self.assertRaises(ValueError):
                    load_ichikawa_fig5_projection(*args)
                p.unlink()
                p.symlink_to(Path(orig).absolute())
                with self.assertRaises(ValueError):
                    load_ichikawa_fig5_projection(*args)
                p.unlink()
                self.assertEqual(Path(orig).read_bytes(), pristine)

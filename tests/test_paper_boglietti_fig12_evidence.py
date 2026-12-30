import copy
import os
import tempfile
import unittest
from pathlib import Path

from benchmarks.paper_inventory import classic_inventory
from tools.workbench.paper_boglietti_fig12_evidence import (
    RESULT_SHA,
    load_boglietti_fig12_projection,
    render_local_boglietti_fig12,
)

ROW = next(r for r in classic_inventory()[0] if r["id"] == "9.2")
RESULT = os.environ.get("OEAL_BOGLIETTI_FIG12_RESULT")
SOURCE = os.environ.get("OEAL_BOGLIETTI_FIG12_PDF")


class BogliettiFig12PanelTest(unittest.TestCase):
    def test_wrong_identity(self):
        with self.assertRaises(ValueError):
            load_boglietti_fig12_projection("/missing", "0" * 64, "/missing", ROW)
        r = copy.deepcopy(ROW)
        r["hardware_gate"] = "verified"
        with self.assertRaises(ValueError):
            load_boglietti_fig12_projection("/missing", RESULT_SHA, "/missing", r)

    @unittest.skipUnless(RESULT and SOURCE, "exact local source/result required")
    def test_actual(self):
        args = (RESULT, RESULT_SHA, SOURCE, ROW)
        h = render_local_boglietti_fig12(load_boglietti_fig12_projection(*args))
        self.assertEqual(h, render_local_boglietti_fig12(load_boglietti_fig12_projection(*args)))
        for token in (
            "Fig.4",
            "Mejuto",
            "17…23 K",
            "0 K",
            "439…442",
            "419…422",
            "63…69",
            "48…55",
            "0.99379…1.24717",
            "379.99558",
            "370.47238",
            "6/6、6/6",
            "5/6",
            "7200",
            "不计留出",
            "非实测",
            "不意味着相同总铜损",
        ):
            self.assertIn(token, h)
        self.assertEqual(h.count("内部留出"), 12)
        self.assertEqual(h.count("否（保留）"), 2)
        for token in (RESULT, SOURCE, "<img", "<svg", "<script", "base64,", ".pdf"):
            self.assertNotIn(token, h)

    @unittest.skipUnless(RESULT and SOURCE, "exact local source/result required")
    def test_mutation_alias(self):
        with tempfile.TemporaryDirectory() as tmp:
            for original, is_pdf in ((SOURCE, True), (RESULT, False)):
                p = Path(tmp) / ("source.pdf" if is_pdf else "result.json")
                b = bytearray(Path(original).read_bytes())
                b[len(b) // 2] ^= 1
                p.write_bytes(b)
                args = (RESULT, RESULT_SHA, p, ROW) if is_pdf else (p, RESULT_SHA, SOURCE, ROW)
                with self.assertRaises(ValueError):
                    load_boglietti_fig12_projection(*args)
                p.unlink()
                p.symlink_to(Path(original).absolute())
                with self.assertRaises(ValueError):
                    load_boglietti_fig12_projection(*args)

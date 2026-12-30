import copy
import os
import tempfile
import unittest
from pathlib import Path

from benchmarks.paper_inventory import classic_inventory
from tools.workbench.paper_liu_fig10_cooling_evidence import (
    RESULT_SHA,
    load_liu_fig10_cooling_projection,
    render_local_liu_fig10_cooling,
)

ROW = next(r for r in classic_inventory()[0] if r["id"] == "3.2")
RESULT = os.environ.get("OEAL_LIU_FIG10_RESULT")
SOURCE = os.environ.get("OEAL_LIU_PDF")


class LiuFig10CoolingPanelTest(unittest.TestCase):
    def test_wrong_identity(self):
        with self.assertRaises(ValueError):
            load_liu_fig10_cooling_projection("/missing", "0" * 64, "/missing", ROW)
        r = copy.deepcopy(ROW)
        r["hardware_gate"] = "verified"
        with self.assertRaises(ValueError):
            load_liu_fig10_cooling_projection("/missing", RESULT_SHA, "/missing", r)

    @unittest.skipUnless(RESULT and SOURCE, "exact result/source required; no optional renderer")
    def test_actual_panel(self):
        args = (RESULT, RESULT_SHA, SOURCE, ROW)
        h = render_local_liu_fig10_cooling(load_liu_fig10_cooling_projection(*args))
        self.assertEqual(
            h, render_local_liu_fig10_cooling(load_liu_fig10_cooling_projection(*args))
        )
        for token in (
            "0.36466",
            "0.36670",
            "0.23256",
            "0.24419",
            "0.21687",
            "0.50602",
            "0.13043",
            "0.33913",
            "保守图像区间重合",
            "0/20/29 min",
            "8.946/6.276",
            "τ=8 min",
            "0.37185",
            "78.78974",
            "4.06091",
            "900 拍",
            "Fig.5/6",
            "Fig.7",
            "Fig.9",
        ):
            self.assertIn(token, h)
        for token in (
            RESULT,
            SOURCE,
            "<img",
            "<svg",
            "<script",
            "base64,",
            ".pdf",
            "source_data_tip_values",
        ):
            self.assertNotIn(token, h)

    @unittest.skipUnless(RESULT and SOURCE, "exact result/source required; no optional renderer")
    def test_mutation_and_alias(self):
        with tempfile.TemporaryDirectory() as tmp:
            for original, is_pdf in ((SOURCE, True), (RESULT, False)):
                p = Path(tmp) / ("source.pdf" if is_pdf else "result.json")
                b = bytearray(Path(original).read_bytes())
                b[len(b) // 2] ^= 1
                p.write_bytes(b)
                args = (RESULT, RESULT_SHA, p, ROW) if is_pdf else (p, RESULT_SHA, SOURCE, ROW)
                with self.assertRaises(ValueError):
                    load_liu_fig10_cooling_projection(*args)
                p.unlink()
                p.symlink_to(Path(original).absolute())
                with self.assertRaises(ValueError):
                    load_liu_fig10_cooling_projection(*args)

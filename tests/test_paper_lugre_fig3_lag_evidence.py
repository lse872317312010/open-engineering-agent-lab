import copy
import os
import tempfile
import unittest
from pathlib import Path

from benchmarks.paper_inventory import classic_inventory
from tools.workbench.paper_lugre_fig3_lag_evidence import (
    RESULT_SHA,
    load_lugre_fig3_lag_projection,
    render_local_lugre_fig3_lag,
)

ROW = next(r for r in classic_inventory()[0] if r["id"] == "6.1")
RESULT = os.environ.get("OEAL_LUGRE_FIG3_RESULT")
SOURCE = os.environ.get("OEAL_LUGRE_PDF")


class LuGreFig3PanelTest(unittest.TestCase):
    def test_wrong_identity(self):
        with self.assertRaises(ValueError):
            load_lugre_fig3_lag_projection("/absent", "0" * 64, "/absent", ROW)
        r = copy.deepcopy(ROW)
        r["hardware_gate"] = "verified"
        with self.assertRaises(ValueError):
            load_lugre_fig3_lag_projection("/absent", RESULT_SHA, "/absent", r)

    @unittest.skipUnless(
        RESULT and SOURCE, "exact local result/source required; no renderer extras"
    )
    def test_actual_panel(self):
        args = (RESULT, RESULT_SHA, SOURCE, ROW)
        h = render_local_lugre_fig3_lag(load_lugre_fig3_lag_projection(*args))
        self.assertEqual(h, render_local_lugre_fig3_lag(load_lugre_fig3_lag_projection(*args)))
        for token in (
            "0.397–2.591",
            "1.5 mm/s",
            "1.1 mm/s",
            "不是原作者精确输入",
            "71,627",
            "7/7",
            "1/7",
            "0.11117",
            "0.0006486",
            "Fig.4",
            "Fig.6",
            "Eq.15",
            "无原始实际输入",
            "完整科学验收",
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
            "source_width_N",
        ):
            self.assertNotIn(token, h)

    @unittest.skipUnless(
        RESULT and SOURCE, "exact local result/source required; no renderer extras"
    )
    def test_mutation_and_alias(self):
        with tempfile.TemporaryDirectory() as tmp:
            for original, is_pdf in ((SOURCE, True), (RESULT, False)):
                p = Path(tmp) / ("source.pdf" if is_pdf else "result.json")
                raw = bytearray(Path(original).read_bytes())
                raw[len(raw) // 2] ^= 1
                p.write_bytes(raw)
                args = (RESULT, RESULT_SHA, p, ROW) if is_pdf else (p, RESULT_SHA, SOURCE, ROW)
                with self.assertRaises(ValueError):
                    load_lugre_fig3_lag_projection(*args)
                p.unlink()
                p.symlink_to(Path(original).absolute())
                with self.assertRaises(ValueError):
                    load_lugre_fig3_lag_projection(*args)

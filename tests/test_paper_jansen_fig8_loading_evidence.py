import copy
import os
import tempfile
import unittest
from pathlib import Path

from benchmarks.paper_inventory import classic_inventory
from tools.workbench.paper_jansen_fig8_loading_evidence import (
    RESULT_SHA,
    load_jansen_fig8_loading_projection,
    render_local_jansen_fig8_loading,
)

ROW = next(r for r in classic_inventory()[0] if r["id"] == "5.5")
RESULT = os.environ.get("OEAL_JANSEN_FIG8_RESULT")
SOURCE = os.environ.get("OEAL_JANSEN_PDF")


class JansenFig8PanelTest(unittest.TestCase):
    def test_wrong_identity(self):
        with self.assertRaises(ValueError):
            load_jansen_fig8_loading_projection("/missing", "0" * 64, "/missing", ROW)
        row = copy.deepcopy(ROW)
        row["hardware_gate"] = "verified"
        with self.assertRaises(ValueError):
            load_jansen_fig8_loading_projection("/missing", RESULT_SHA, "/missing", row)

    @unittest.skipUnless(RESULT and SOURCE, "exact result/source required; no optional renderer")
    def test_actual_panel(self):
        args = (RESULT, RESULT_SHA, SOURCE, ROW)
        h = render_local_jansen_fig8_loading(load_jansen_fig8_loading_projection(*args))
        self.assertEqual(
            h, render_local_jansen_fig8_loading(load_jansen_fig8_loading_projection(*args))
        )
        for token in (
            "0.30038",
            "2.05732",
            "0.04467",
            "0.27163",
            "79.85°",
            "0.27297",
            "78.16°",
            "60 Hz 输入被现有 HFI 适配器拒绝",
            "500 Hz/1 V",
            "相位不可辨识",
            "Fig.10",
            "Fig.12/13",
            "硬件验收",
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
            "impedance_magnitudes",
        ):
            self.assertNotIn(token, h)

    @unittest.skipUnless(RESULT and SOURCE, "exact result/source required; no optional renderer")
    def test_mutation_and_alias(self):
        with tempfile.TemporaryDirectory() as tmp:
            for original, is_pdf in ((SOURCE, True), (RESULT, False)):
                p = Path(tmp) / ("source.pdf" if is_pdf else "result.json")
                raw = bytearray(Path(original).read_bytes())
                raw[len(raw) // 2] ^= 1
                p.write_bytes(raw)
                args = (RESULT, RESULT_SHA, p, ROW) if is_pdf else (p, RESULT_SHA, SOURCE, ROW)
                with self.assertRaises(ValueError):
                    load_jansen_fig8_loading_projection(*args)
                p.unlink()
                p.symlink_to(Path(original).absolute())
                with self.assertRaises(ValueError):
                    load_jansen_fig8_loading_projection(*args)

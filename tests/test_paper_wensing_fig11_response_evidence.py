import copy
import os
import tempfile
import unittest
from pathlib import Path

from benchmarks.paper_inventory import classic_inventory
from tools.workbench.paper_wensing_fig11_response_evidence import (
    RESULT_SHA,
    load_wensing_fig11_response_projection,
    render_local_wensing_fig11_response,
)

ROW = next(r for r in classic_inventory()[0] if r["id"] == "8.2")
RESULT = os.environ.get("OEAL_WENSING_FIG11_RESULT")
SOURCE = os.environ.get("OEAL_WENSING_PDF")


class WensingFig11ResponsePanelTest(unittest.TestCase):
    def test_wrong_identity(self):
        with self.assertRaises(ValueError):
            load_wensing_fig11_response_projection("/missing", "0" * 64, "/missing", ROW)
        row = copy.deepcopy(ROW)
        row["hardware_gate"] = "verified"
        with self.assertRaises(ValueError):
            load_wensing_fig11_response_projection("/missing", RESULT_SHA, "/missing", row)

    @unittest.skipUnless(RESULT and SOURCE, "exact source/result required, no optional dependency")
    def test_actual_panel(self):
        args = (RESULT, RESULT_SHA, SOURCE, ROW)
        h = render_local_wensing_fig11_response(load_wensing_fig11_response_projection(*args))
        self.assertEqual(
            h, render_local_wensing_fig11_response(load_wensing_fig11_response_projection(*args))
        )
        for token in (
            "0.593",
            "1.078",
            "4.332",
            "0.875/3.38",
            "76.10",
            "91.81",
            "52.266",
            "73.301",
            "119.486",
            "113.796",
            "71.194",
            "75.327",
            "112.255",
            "115.461",
            "27 组",
            "18 组",
            "Fig.13–15",
            "非同一量",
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
            "display_metrics",
        ):
            self.assertNotIn(token, h)

    @unittest.skipUnless(RESULT and SOURCE, "exact source/result required, no optional dependency")
    def test_mutation_and_alias(self):
        with tempfile.TemporaryDirectory() as tmp:
            for original, is_pdf in ((SOURCE, True), (RESULT, False)):
                p = Path(tmp) / ("source.pdf" if is_pdf else "result.json")
                data = bytearray(Path(original).read_bytes())
                data[len(data) // 2] ^= 1
                p.write_bytes(data)
                args = (RESULT, RESULT_SHA, p, ROW) if is_pdf else (p, RESULT_SHA, SOURCE, ROW)
                with self.assertRaises(ValueError):
                    load_wensing_fig11_response_projection(*args)
                p.unlink()
                p.symlink_to(Path(original).absolute())
                with self.assertRaises(ValueError):
                    load_wensing_fig11_response_projection(*args)

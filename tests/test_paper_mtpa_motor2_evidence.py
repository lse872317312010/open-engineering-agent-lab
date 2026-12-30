import copy
import os
import tempfile
import unittest
from pathlib import Path

from benchmarks.paper_inventory import inventory
from tools.workbench.paper_mtpa_motor2_evidence import (
    DOI,
    RESULT_SHA,
    load_mtpa_motor2_projection,
    render_local_mtpa_motor2,
)

ROW = next(r for r in inventory()[0] if r["doi"] == DOI)
RESULT = os.environ.get("OEAL_MTPA_MOTOR2_RESULT")
SOURCE = os.environ.get("OEAL_MTPA_PDF")


class MTPAMotor2PanelTest(unittest.TestCase):
    def test_wrong_identity(self):
        with self.assertRaises(ValueError):
            load_mtpa_motor2_projection("/absent", "0" * 64, "/absent", ROW)
        row = copy.deepcopy(ROW)
        row["hardware"] = "verified"
        with self.assertRaises(ValueError):
            load_mtpa_motor2_projection("/absent", RESULT_SHA, "/absent", row)

    @unittest.skipUnless(
        RESULT and SOURCE, "exact local result/source required; no renderer extras"
    )
    def test_actual_panel(self):
        args = (RESULT, RESULT_SHA, SOURCE, ROW)
        html = render_local_mtpa_motor2(load_mtpa_motor2_projection(*args))
        self.assertEqual(html, render_local_mtpa_motor2(load_mtpa_motor2_projection(*args)))
        for token in (
            "32.9 mH",
            "38.1 mH",
            "0/15",
            "15/15",
            "1/12",
            "Motor 1 Fig.8/9",
            "3.1344",
            "3.1600",
            "同一辨识非线性转矩映射",
            "未验证 Fig.16",
            "硬件验收仍未确认",
        ):
            self.assertIn(token, html)
        for token in (
            RESULT,
            SOURCE,
            "<img",
            "<svg",
            "<script",
            "base64,",
            ".pdf",
            "display_id_interval",
        ):
            self.assertNotIn(token, html)

    @unittest.skipUnless(
        RESULT and SOURCE, "exact local result/source required; no renderer extras"
    )
    def test_tamper_and_alias(self):
        with tempfile.TemporaryDirectory() as tmp:
            for original, is_pdf in ((SOURCE, True), (RESULT, False)):
                p = Path(tmp) / ("source.pdf" if is_pdf else "result.json")
                raw = bytearray(Path(original).read_bytes())
                raw[len(raw) // 2] ^= 1
                p.write_bytes(raw)
                args = (RESULT, RESULT_SHA, p, ROW) if is_pdf else (p, RESULT_SHA, SOURCE, ROW)
                with self.assertRaises(ValueError):
                    load_mtpa_motor2_projection(*args)
                p.unlink()
                p.symlink_to(Path(original).absolute())
                with self.assertRaises(ValueError):
                    load_mtpa_motor2_projection(*args)

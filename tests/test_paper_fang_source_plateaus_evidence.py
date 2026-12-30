import copy
import os
import tempfile
import unittest
from pathlib import Path

from benchmarks.paper_inventory import inventory
from tools.workbench.paper_fang_source_plateaus_evidence import (
    DOI,
    RESULT_SHA,
    load_fang_source_plateaus_projection,
    render_local_fang_source_plateaus,
)

ROW = next(r for r in inventory()[0] if r["doi"] == DOI)
RESULT = os.environ.get("OEAL_FANG_DISPLAY_RESULT")
PDF = os.environ.get("OEAL_FANG_PDF")


class FangSourcePlateauEvidenceTest(unittest.TestCase):
    def test_wrong_historical_row_and_result_identity(self):
        row = copy.deepcopy(ROW)
        row["hardware"] = "confirmed"
        with self.assertRaises(ValueError):
            load_fang_source_plateaus_projection("/nonexistent", RESULT_SHA, "/nonexistent", row)
        with self.assertRaises(ValueError):
            load_fang_source_plateaus_projection("/nonexistent", "0" * 64, "/nonexistent", ROW)

    @unittest.skipUnless(RESULT and PDF, "exact operator result/source required")
    def test_actual_source_private_panel(self):
        args = (Path(RESULT), RESULT_SHA, Path(PDF), ROW)
        h = render_local_fang_source_plateaus(load_fang_source_plateaus_projection(*args))
        self.assertEqual(
            h, render_local_fang_source_plateaus(load_fang_source_plateaus_projection(*args))
        )
        for token in (
            "Fig.9/12 原图时序",
            "1 拍预测 / 2 拍电流",
            "并非 ADC/PWM 实测时序",
            "14/60",
            "16/60",
            "0.4302",
            "条件原生保持非负",
            "不替代另行进行的 Fig13 证据",
            "科学验收待核",
        ):
            self.assertIn(token, h)
        for token in (RESULT, PDF, "<script", "<svg", "<img", "base64,"):
            self.assertNotIn(token, h)

    @unittest.skipUnless(RESULT and PDF, "exact operator result/source required")
    def test_exact_bytes_and_alias(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp)
            for source, name in ((RESULT, "result.json"), (PDF, "source.pdf")):
                destination = p / name
                raw = bytearray(Path(source).read_bytes())
                raw[len(raw) // 2] ^= 1
                destination.write_bytes(raw)
                args = (
                    (destination, RESULT_SHA, PDF, ROW)
                    if source == RESULT
                    else (RESULT, RESULT_SHA, destination, ROW)
                )
                with self.assertRaises(ValueError):
                    load_fang_source_plateaus_projection(*args)
                destination.unlink()
                destination.symlink_to(Path(source))
                with self.assertRaises(ValueError):
                    load_fang_source_plateaus_projection(*args)

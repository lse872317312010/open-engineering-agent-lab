import copy
import os
import shutil
import tempfile
import unittest
from pathlib import Path

from benchmarks.paper_inventory import inventory
from tools.workbench.paper_choi_source_display_evidence import (
    DOI,
    RESULT_SHA,
    load_choi_source_display_projection,
    render_local_choi_source_display,
)

ROW = next(r for r in inventory()[0] if r["doi"] == DOI)
RESULT = os.environ.get("OEAL_CHOI_DISPLAY_RESULT")
SOURCE = os.environ.get("OEAL_CHOI_FIGURES")


class ChoiSourceDisplayEvidenceTest(unittest.TestCase):
    def test_wrong_identity(self):
        with self.assertRaises(ValueError):
            load_choi_source_display_projection("/nonexistent", "0" * 64, "/nonexistent", ROW)
        row = copy.deepcopy(ROW)
        row["hardware"] = "claimed verified"
        with self.assertRaises(ValueError):
            load_choi_source_display_projection("/nonexistent", RESULT_SHA, "/nonexistent", row)

    @unittest.skipUnless(RESULT and SOURCE, "exact local source/result not supplied")
    def test_actual_private_panel(self):
        args = (Path(RESULT), RESULT_SHA, Path(SOURCE), ROW)
        h = render_local_choi_source_display(load_choi_source_display_projection(*args))
        self.assertEqual(
            h, render_local_choi_source_display(load_choi_source_display_projection(*args))
        )
        for token in (
            "1500 rpm",
            "2000 rpm",
            "七个 PI 条件",
            "FL 滞后三项均不兼容",
            "20 Hz 幅比不兼容",
            "两项条件原生峰峰值均不在原图区间",
            "39.52%",
            "A√s，而非 RMS A",
            "11–13 拍",
            "未获得精确全文 PDF",
            "硬件及科学验收仍未确认",
        ):
            self.assertIn(token, h)
        for token in (RESULT, SOURCE, "<img", "<svg", "<script", "fig5.png", "base64,"):
            self.assertNotIn(token, h)

    @unittest.skipUnless(RESULT and SOURCE, "exact local source/result not supplied")
    def test_result_and_source_single_byte_tamper_and_alias(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp)
            result = p / "result.json"
            raw = bytearray(Path(RESULT).read_bytes())
            raw[len(raw) // 2] ^= 1
            result.write_bytes(raw)
            with self.assertRaises(ValueError):
                load_choi_source_display_projection(result, RESULT_SHA, SOURCE, ROW)
            result.unlink()
            result.symlink_to(Path(RESULT))
            with self.assertRaises(ValueError):
                load_choi_source_display_projection(result, RESULT_SHA, SOURCE, ROW)
            source = p / "source"
            shutil.copytree(SOURCE, source)
            for n in (3, 4, 5, 6, 7):
                path = source / f"fig{n}.png"
                original = path.read_bytes()
                raw = bytearray(original)
                raw[len(raw) // 2] ^= 1
                path.write_bytes(raw)
                with self.assertRaisesRegex(ValueError, "source identity differs"):
                    load_choi_source_display_projection(RESULT, RESULT_SHA, source, ROW)
                path.write_bytes(original)
            path = source / "fig7.png"
            path.unlink()
            path.symlink_to(Path(SOURCE) / "fig7.png")
            with self.assertRaises(ValueError):
                load_choi_source_display_projection(RESULT, RESULT_SHA, source, ROW)

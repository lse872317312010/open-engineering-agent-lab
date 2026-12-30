import copy
import os
import tempfile
import unittest
from pathlib import Path

from benchmarks.paper_inventory import classic_inventory
from tools.workbench.paper_ichikawa_ipm_fig89_evidence import (
    RESULT_SHA,
    load_ichikawa_ipm_fig89_projection,
    render_local_ichikawa_ipm_fig89,
)

ROW = next(r for r in classic_inventory()[0] if r["id"] == "3.3")
RESULT = os.environ.get("OEAL_ICHIKAWA_IPM_RESULT")
SOURCE = os.environ.get("OEAL_ICHIKAWA_PDF")


class IchikawaIPMPanelTest(unittest.TestCase):
    def test_wrong_identity(self):
        with self.assertRaises(ValueError):
            load_ichikawa_ipm_fig89_projection("/missing", "0" * 64, "/missing", ROW)
        row = copy.deepcopy(ROW)
        row["hardware_gate"] = "verified"
        with self.assertRaises(ValueError):
            load_ichikawa_ipm_fig89_projection("/missing", RESULT_SHA, "/missing", row)

    @unittest.skipUnless(RESULT and SOURCE, "exact source/result required; no optional renderer")
    def test_actual_panel(self):
        args = (RESULT, RESULT_SHA, SOURCE, ROW)
        h = render_local_ichikawa_ipm_fig89(load_ichikawa_ipm_fig89_projection(*args))
        self.assertEqual(
            h, render_local_ichikawa_ipm_fig89(load_ichikawa_ipm_fig89_projection(*args))
        )
        for token in (
            "0.2641",
            "1.0804",
            "18.3803",
            "14.3706",
            "0.816335",
            "0.00227645",
            "2.70915",
            "1970 拍",
            "7880",
            "第70拍",
            "5.003320",
            "电压参考而不是独立实测端电压",
            "SPM Fig.6/7/10",
            "IPM Fig.11 LPF",
            "科学与硬件验收",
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
            "source_display",
        ):
            self.assertNotIn(token, h)

    @unittest.skipUnless(RESULT and SOURCE, "exact source/result required; no optional renderer")
    def test_mutation_and_alias(self):
        with tempfile.TemporaryDirectory() as tmp:
            for original, is_pdf in ((SOURCE, True), (RESULT, False)):
                p = Path(tmp) / ("source.pdf" if is_pdf else "result.json")
                raw = bytearray(Path(original).read_bytes())
                raw[len(raw) // 2] ^= 1
                p.write_bytes(raw)
                args = (RESULT, RESULT_SHA, p, ROW) if is_pdf else (p, RESULT_SHA, SOURCE, ROW)
                with self.assertRaises(ValueError):
                    load_ichikawa_ipm_fig89_projection(*args)
                p.unlink()
                p.symlink_to(Path(original).absolute())
                with self.assertRaises(ValueError):
                    load_ichikawa_ipm_fig89_projection(*args)

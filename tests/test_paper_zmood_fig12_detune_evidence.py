import copy
import os
import tempfile
import unittest
from pathlib import Path

from benchmarks.paper_inventory import classic_inventory
from tools.workbench.paper_zmood_fig12_detune_evidence import (
    RESULT_SHA,
    load_zmood_fig12_detune_projection,
    render_local_zmood_fig12_detune,
)

ROW = next(r for r in classic_inventory()[0] if r["id"] == "4.2")
RESULT = os.environ.get("OEAL_ZMOOD_FIG12_RESULT")
SOURCE = os.environ.get("OEAL_ZMOOD_PDF")


class ZmoodFig12EvidenceTest(unittest.TestCase):
    def test_wrong_identity(self):
        with self.assertRaises(ValueError):
            load_zmood_fig12_detune_projection("/absent", "0" * 64, "/absent", ROW)
        modified = copy.deepcopy(ROW)
        modified["hardware_gate"] = "verified"
        with self.assertRaises(ValueError):
            load_zmood_fig12_detune_projection("/absent", RESULT_SHA, "/absent", modified)

    @unittest.skipUnless(RESULT and SOURCE, "exact local result/source not supplied")
    def test_actual_panel(self):
        args = (RESULT, RESULT_SHA, SOURCE, ROW)
        h = render_local_zmood_fig12_detune(load_zmood_fig12_detune_projection(*args))
        self.assertEqual(
            h, render_local_zmood_fig12_detune(load_zmood_fig12_detune_projection(*args))
        )
        for token in (
            "12/12",
            "8/12",
            "1/12",
            "0/4",
            "8.0000",
            "-22.1633",
            "-29.0103",
            "-30.2862",
            "-1.0055",
            "Fig.9",
            "无损谐振点奇异",
            "硬件验收仍未确认",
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
            "display_interval",
        ):
            self.assertNotIn(token, h)

    @unittest.skipUnless(RESULT and SOURCE, "exact local result/source not supplied")
    def test_tampered_and_linked(self):
        with tempfile.TemporaryDirectory() as tmp:
            for original, is_source in ((SOURCE, True), (RESULT, False)):
                path = Path(tmp) / ("source.pdf" if is_source else "result.json")
                raw = bytearray(Path(original).read_bytes())
                raw[len(raw) // 2] ^= 1
                path.write_bytes(raw)
                args = (
                    (RESULT, RESULT_SHA, path, ROW)
                    if is_source
                    else (path, RESULT_SHA, SOURCE, ROW)
                )
                with self.assertRaises(ValueError):
                    load_zmood_fig12_detune_projection(*args)
                path.unlink()
                path.symlink_to(Path(original).absolute())
                with self.assertRaises(ValueError):
                    load_zmood_fig12_detune_projection(*args)

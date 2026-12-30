import copy
import os
import tempfile
import unittest
from pathlib import Path

from benchmarks import wang_rst_fig11_locus as m
from benchmarks.paper_inventory import inventory
from tools.workbench.paper_wang_rst_fig11_locus_evidence import (
    DOI,
    RESULT_SHA,
    load_wang_rst_fig11_locus_projection,
    render_local_wang_rst_fig11_locus,
)

ROW = next(r for r in inventory()[0] if r["doi"] == DOI)
RESULT = os.environ.get("OEAL_WANG_RST_FIG11_RESULT")
SOURCE = os.environ.get("OEAL_WANG_RST_PDF")


class WangFig11PanelTest(unittest.TestCase):
    def test_wrong_identity(self):
        with self.assertRaises(ValueError):
            load_wang_rst_fig11_locus_projection("/missing", "0" * 64, "/missing", ROW)
        r = copy.deepcopy(ROW)
        r["hardware"] = "verified"
        with self.assertRaises(ValueError):
            load_wang_rst_fig11_locus_projection("/missing", RESULT_SHA, "/missing", r)

    @unittest.skipUnless(
        RESULT and SOURCE, "exact local source/result required; no optional renderer"
    )
    def test_actual_panel_and_cross_tab(self):
        args = (RESULT, RESULT_SHA, SOURCE, ROW)
        p = load_wang_rst_fig11_locus_projection(*args)
        h = render_local_wang_rst_fig11_locus(p)
        self.assertEqual(
            h, render_local_wang_rst_fig11_locus(load_wang_rst_fig11_locus_projection(*args))
        )
        box = p["boxes"]["2"]
        unstable = inside = 0
        for hz in m.FREQUENCIES:
            for dr in m.PERTURB:
                for dl in m.PERTURB:
                    rr, *_ = m.denominator(2, hz, dr, dl, m.BRANCHES[0])
                    z = max(rr, key=abs)
                    if abs(z) >= 1:
                        unstable += 1
                        inside += int(m.in_box(z, box["zoom_real"], box["zoom_imag"]))
        self.assertEqual((unstable, inside), (15, 0))
        for token in (
            "1,600",
            "15/400",
            "1.0483246",
            "112.09296",
            "325/326",
            "325/350",
            "365/385",
            "384/400",
            "这 15 项均在放大图外",
            "Fig.14/15",
            "不证明作者错误",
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
            "source_zoom_boxes",
        ):
            self.assertNotIn(token, h)

    @unittest.skipUnless(
        RESULT and SOURCE, "exact local source/result required; no optional renderer"
    )
    def test_mutation_and_alias(self):
        with tempfile.TemporaryDirectory() as tmp:
            for original, is_pdf in ((SOURCE, True), (RESULT, False)):
                p = Path(tmp) / ("source.pdf" if is_pdf else "result.json")
                data = bytearray(Path(original).read_bytes())
                data[len(data) // 2] ^= 1
                p.write_bytes(data)
                args = (RESULT, RESULT_SHA, p, ROW) if is_pdf else (p, RESULT_SHA, SOURCE, ROW)
                with self.assertRaises(ValueError):
                    load_wang_rst_fig11_locus_projection(*args)
                p.unlink()
                p.symlink_to(Path(original).absolute())
                with self.assertRaises(ValueError):
                    load_wang_rst_fig11_locus_projection(*args)

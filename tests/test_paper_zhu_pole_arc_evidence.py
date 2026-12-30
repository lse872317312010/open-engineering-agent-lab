import json
import os
import tempfile
import unittest
from pathlib import Path

from tools.workbench import paper_zhu_pole_arc_evidence as m

ROOT = Path(__file__).resolve().parents[1]
ROW = next(
    r
    for r in json.loads((ROOT / "src/oeal/data/paper-experiments.json").read_text())["entries"]
    if r["doi"] == m.DOI
)


class ZhuArcPanelTests(unittest.TestCase):
    def test_wrong_entry(self):
        with self.assertRaises(ValueError):
            m.load_zhu_pole_arc_projection(
                "/missing", m.RESULT_SHA, "/missing", dict(ROW, doi="other")
            )

    def test_wrong_result(self):
        with self.assertRaises(ValueError):
            m.load_zhu_pole_arc_projection("/missing", "0" * 64, "/missing", ROW)

    @unittest.skipUnless(
        os.getenv("OEAL_ZHU_ARC_RESULT") and os.getenv("OEAL_ZHU_PDF"),
        "exact source and reviewed aggregate absent",
    )
    def test_actual(self):
        p = m.load_zhu_pole_arc_projection(
            os.environ["OEAL_ZHU_ARC_RESULT"], m.RESULT_SHA, os.environ["OEAL_ZHU_PDF"], ROW
        )
        html = m.render_local_zhu_pole_arc(p)
        for v in (
            "0.913",
            "0.024111",
            "-0.512174",
            "-0.264799",
            "2814",
            "六个留出均不匹配",
            "未通过",
        ):
            self.assertIn(v, html.replace("−", "-").replace("α=.", "α=0.").replace("k₂=.", "k₂=0."))
        self.assertNotIn(os.environ["OEAL_ZHU_PDF"], html)
        with tempfile.TemporaryDirectory() as d:
            wrong = Path(d) / "wrong.pdf"
            wrong.write_bytes(b"wrong")
            with self.assertRaises(ValueError):
                m.load_zhu_pole_arc_projection(
                    os.environ["OEAL_ZHU_ARC_RESULT"], m.RESULT_SHA, wrong, ROW
                )

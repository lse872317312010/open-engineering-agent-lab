import json
import os
import tempfile
import unittest
from pathlib import Path

from tools.workbench import paper_zhu_measured_fig2_evidence as m

ROOT = Path(__file__).resolve().parents[1]
ROW = next(
    r
    for r in json.loads((ROOT / "src/oeal/data/paper-experiments.json").read_text())["entries"]
    if r["doi"] == m.DOI
)


class ZhuMeasuredPanelTests(unittest.TestCase):
    def test_wrong_entry(self):
        with self.assertRaises(ValueError):
            m.load_zhu_measured_fig2_projection(
                "/missing", m.RESULT_SHA, "/missing", dict(ROW, doi="other")
            )

    def test_wrong_result(self):
        with self.assertRaises(ValueError):
            m.load_zhu_measured_fig2_projection("/missing", "0" * 64, "/missing", ROW)

    @unittest.skipUnless(
        os.getenv("OEAL_ZHU_MEASURED_RESULT") and os.getenv("OEAL_ZHU_PDF"),
        "exact source and reviewed aggregate absent",
    )
    def test_actual(self):
        p = m.load_zhu_measured_fig2_projection(
            os.environ["OEAL_ZHU_MEASURED_RESULT"], m.RESULT_SHA, os.environ["OEAL_ZHU_PDF"], ROW
        )
        html = m.render_local_zhu_measured_fig2(p)
        for v in ("3/11", "7/11", "4/11", "9/11", "1/11", "31", "不重构原始测量记录", "未通过"):
            self.assertIn(v, html)
        self.assertNotIn(os.environ["OEAL_ZHU_PDF"], html)
        with tempfile.TemporaryDirectory() as d:
            wrong = Path(d) / "wrong.pdf"
            wrong.write_bytes(b"wrong")
            with self.assertRaises(ValueError):
                m.load_zhu_measured_fig2_projection(
                    os.environ["OEAL_ZHU_MEASURED_RESULT"], m.RESULT_SHA, wrong, ROW
                )

import json
import os
import tempfile
import unittest
from pathlib import Path

from tools.workbench import paper_liu_series_resistor_evidence as m

ROOT = Path(__file__).resolve().parents[1]
DATA = json.loads((ROOT / "src/oeal/data/paper-experiments.json").read_text())
ROW = next(r for r in DATA["entries"] if r["doi"] == m.DOI)


class LiuSeriesPanelTests(unittest.TestCase):
    def test_wrong_catalog(self):
        with self.assertRaises(ValueError):
            m.load_liu_series_resistor_projection(
                "/missing", m.RESULT_SHA, "/missing", dict(ROW, doi="other")
            )

    def test_wrong_digest(self):
        with self.assertRaises(ValueError):
            m.load_liu_series_resistor_projection("/missing", "0" * 64, "/missing", ROW)

    @unittest.skipUnless(
        os.getenv("OEAL_LIU_SERIES_RESULT") and os.getenv("OEAL_LIU_PDF"),
        "local review materials absent",
    )
    def test_actual(self):
        p = m.load_liu_series_resistor_projection(
            os.environ["OEAL_LIU_SERIES_RESULT"], m.RESULT_SHA, os.environ["OEAL_LIU_PDF"], ROW
        )
        html = m.render_local_liu_series_resistor(p)
        for value in (
            "0.373",
            "0.787",
            "0.325363",
            "0.723657",
            "0.309657",
            "8.360",
            "17.639",
            "1824",
            "失败比较",
            "未通过",
        ):
            self.assertIn(value, html)
        self.assertNotIn(os.environ["OEAL_LIU_PDF"], html)
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "wrong.pdf"
            p.write_bytes(b"wrong")
            with self.assertRaises(ValueError):
                m.load_liu_series_resistor_projection(
                    os.environ["OEAL_LIU_SERIES_RESULT"], m.RESULT_SHA, p, ROW
                )

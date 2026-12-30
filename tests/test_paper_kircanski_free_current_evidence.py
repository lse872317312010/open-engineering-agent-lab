import json
import os
import tempfile
import unittest
from pathlib import Path

from tools.workbench import paper_kircanski_free_current_evidence as m

ROOT = Path(__file__).resolve().parents[1]
ROW = next(
    r
    for r in json.loads((ROOT / "src/oeal/data/paper-experiments.json").read_text())["entries"]
    if r["doi"] == m.DOI
)


class KircanskiFreeCurrentPanelTests(unittest.TestCase):
    def test_wrong_entry(self):
        with self.assertRaises(ValueError):
            m.load_kircanski_free_current_projection(
                "/missing", m.RESULT_SHA, "/missing", dict(ROW, doi="other")
            )

    def test_wrong_result(self):
        with self.assertRaises(ValueError):
            m.load_kircanski_free_current_projection("/missing", "0" * 64, "/missing", ROW)

    @unittest.skipUnless(
        os.getenv("OEAL_KIRCANSKI_CURRENT_RESULT") and os.getenv("OEAL_KIRCANSKI_PDF"),
        "exact source and reviewed aggregate absent",
    )
    def test_actual(self):
        p = m.load_kircanski_free_current_projection(
            os.environ["OEAL_KIRCANSKI_CURRENT_RESULT"],
            m.RESULT_SHA,
            os.environ["OEAL_KIRCANSKI_PDF"],
            ROW,
        )
        html = m.render_local_kircanski_free_current(p)
        for value in (
            "120000",
            "295.230",
            "319.264",
            "262.272",
            "274.086",
            "260.944",
            "281.475",
            "不可唯一辨识",
            "未通过",
        ):
            self.assertIn(value, html)
        self.assertNotIn(os.environ["OEAL_KIRCANSKI_PDF"], html)
        with tempfile.TemporaryDirectory() as d:
            wrong = Path(d) / "wrong.pdf"
            wrong.write_bytes(b"wrong")
            with self.assertRaises(ValueError):
                m.load_kircanski_free_current_projection(
                    os.environ["OEAL_KIRCANSKI_CURRENT_RESULT"], m.RESULT_SHA, wrong, ROW
                )

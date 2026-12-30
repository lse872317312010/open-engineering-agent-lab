import json
import os
import tempfile
import unittest
from pathlib import Path

from tools.workbench import paper_kircanski_stiffness_display_evidence as m

ROOT = Path(__file__).resolve().parents[1]
ROW = next(
    r
    for r in json.loads((ROOT / "src/oeal/data/paper-experiments.json").read_text())["entries"]
    if r["doi"] == m.DOI
)


class KircanskiStiffnessDisplayPanelTests(unittest.TestCase):
    def test_wrong_entry(self):
        with self.assertRaises(ValueError):
            m.load_kircanski_stiffness_display_projection(
                "/missing", m.RESULT_SHA, "/missing", dict(ROW, doi="wrong")
            )

    def test_wrong_result(self):
        with self.assertRaises(ValueError):
            m.load_kircanski_stiffness_display_projection("/missing", "0" * 64, "/missing", ROW)

    @unittest.skipUnless(
        os.getenv("OEAL_KIRCANSKI_STIFFNESS_RESULT") and os.getenv("OEAL_KIRCANSKI_PDF"),
        "exact source and reviewed aggregate absent",
    )
    def test_actual(self):
        path = os.environ["OEAL_KIRCANSKI_STIFFNESS_RESULT"]
        pdf = os.environ["OEAL_KIRCANSKI_PDF"]
        html = m.render_local_kircanski_stiffness_display(
            m.load_kircanski_stiffness_display_projection(path, m.RESULT_SHA, pdf, ROW)
        )
        for v in ("19.659", "35.454", "-11.082", "10.825", "0/6", "3/6", "4/6", "未通过"):
            self.assertIn(v, html)
        self.assertEqual(html.count("<tr>"), 16)
        self.assertNotIn(pdf, html)
        self.assertNotIn(path, html)
        with tempfile.TemporaryDirectory() as tmp:
            wrong = Path(tmp) / "wrong.pdf"
            wrong.write_bytes(b"wrong")
            with self.assertRaises(ValueError):
                m.load_kircanski_stiffness_display_projection(path, m.RESULT_SHA, wrong, ROW)

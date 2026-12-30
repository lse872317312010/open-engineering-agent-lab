import json
import os
import tempfile
import unittest
from pathlib import Path

from tools.workbench import paper_kahsay_sim_difference_evidence as m

ROOT = Path(__file__).resolve().parents[1]
ROW = next(
    r
    for r in json.loads((ROOT / "src/oeal/data/paper-experiments.json").read_text())["entries"]
    if r["doi"] == m.DOI
)


class KahsayDifferencePanelTests(unittest.TestCase):
    def test_wrong_entry(self):
        with self.assertRaises(ValueError):
            m.load_kahsay_sim_difference_projection(
                "/missing", m.RESULT_SHA, "/missing", dict(ROW, doi="wrong")
            )

    def test_wrong_result(self):
        with self.assertRaises(ValueError):
            m.load_kahsay_sim_difference_projection("/missing", "0" * 64, "/missing", ROW)

    @unittest.skipUnless(
        os.getenv("OEAL_KAHSAY_DIFFERENCE_RESULT") and os.getenv("OEAL_KAHSAY_PDF"),
        "exact source and aggregate absent",
    )
    def test_actual(self):
        path = os.environ["OEAL_KAHSAY_DIFFERENCE_RESULT"]
        pdf = os.environ["OEAL_KAHSAY_PDF"]
        html = m.render_local_kahsay_sim_difference(
            m.load_kahsay_sim_difference_projection(path, m.RESULT_SHA, pdf, ROW)
        )
        self.assertEqual(html.count("<tr>"), 18)
        for v in ("404", "12/12", "3/4", "4/4", "1.776e-15", "未通过"):
            self.assertIn(v, html)
        self.assertNotIn(path, html)
        self.assertNotIn(pdf, html)
        with tempfile.TemporaryDirectory() as tmp:
            wrong = Path(tmp) / "wrong.pdf"
            wrong.write_bytes(b"wrong")
            with self.assertRaises(ValueError):
                m.load_kahsay_sim_difference_projection(path, m.RESULT_SHA, wrong, ROW)

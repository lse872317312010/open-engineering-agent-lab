import json
import os
import tempfile
import unittest
from pathlib import Path

from tools.workbench import paper_wallscheid_best_fit_evidence as m

ROOT = Path(__file__).resolve().parents[1]
ROW = next(
    r
    for r in json.loads((ROOT / "src/oeal/data/paper-experiments.json").read_text())["entries"]
    if r["doi"] == m.DOI
)


class WallscheidBestFitPanelTests(unittest.TestCase):
    def test_wrong_entry(self):
        with self.assertRaises(ValueError):
            m.load_wallscheid_best_fit_projection(
                "/missing", m.RESULT_SHA, "/missing", dict(ROW, doi="other")
            )

    def test_wrong_result(self):
        with self.assertRaises(ValueError):
            m.load_wallscheid_best_fit_projection("/missing", "0" * 64, "/missing", ROW)

    @unittest.skipUnless(
        os.getenv("OEAL_WALLSCHEID_BEST_FIT_RESULT") and os.getenv("OEAL_WALLSCHEID_PDF"),
        "exact source and reviewed aggregate absent",
    )
    def test_actual(self):
        p = m.load_wallscheid_best_fit_projection(
            os.environ["OEAL_WALLSCHEID_BEST_FIT_RESULT"],
            m.RESULT_SHA,
            os.environ["OEAL_WALLSCHEID_PDF"],
            ROW,
        )
        html = m.render_local_wallscheid_best_fit(p)
        for v in ("32000", "0.566", "0.567", "0.220", "83.923", "82.406", "八项原印", "未通过"):
            self.assertIn(v, html)
        self.assertNotIn(os.environ["OEAL_WALLSCHEID_PDF"], html)
        with tempfile.TemporaryDirectory() as d:
            wrong = Path(d) / "wrong.pdf"
            wrong.write_bytes(b"wrong")
            with self.assertRaises(ValueError):
                m.load_wallscheid_best_fit_projection(
                    os.environ["OEAL_WALLSCHEID_BEST_FIT_RESULT"], m.RESULT_SHA, wrong, ROW
                )

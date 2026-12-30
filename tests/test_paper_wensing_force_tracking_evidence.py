import json
import os
import tempfile
import unittest
from pathlib import Path

from tools.workbench import paper_wensing_force_tracking_evidence as m

ROOT = Path(__file__).resolve().parents[1]
ROW = next(
    r
    for r in json.loads((ROOT / "src/oeal/data/paper-experiments.json").read_text())["entries"]
    if r["doi"] == m.DOI
)


class WensingForcePanelTests(unittest.TestCase):
    def test_wrong_entry(self):
        with self.assertRaises(ValueError):
            m.load_wensing_force_tracking_projection(
                "/missing", m.RESULT_SHA, "/missing", dict(ROW, doi="other")
            )

    def test_wrong_result(self):
        with self.assertRaises(ValueError):
            m.load_wensing_force_tracking_projection("/missing", "0" * 64, "/missing", ROW)

    @unittest.skipUnless(
        os.getenv("OEAL_WENSING_FORCE_RESULT") and os.getenv("OEAL_WENSING_PDF"),
        "exact source and reviewed aggregate absent",
    )
    def test_actual(self):
        p = m.load_wensing_force_tracking_projection(
            os.environ["OEAL_WENSING_FORCE_RESULT"],
            m.RESULT_SHA,
            os.environ["OEAL_WENSING_PDF"],
            ROW,
        )
        html = m.render_local_wensing_force_tracking(p)
        for v in ("1748", "2042", "24.35", "29.148", "22.763", "2/6", "裁剪缺口不桥接", "未通过"):
            self.assertIn(v, html)
        self.assertNotIn(os.environ["OEAL_WENSING_PDF"], html)
        with tempfile.TemporaryDirectory() as d:
            wrong = Path(d) / "wrong.pdf"
            wrong.write_bytes(b"wrong")
            with self.assertRaises(ValueError):
                m.load_wensing_force_tracking_projection(
                    os.environ["OEAL_WENSING_FORCE_RESULT"], m.RESULT_SHA, wrong, ROW
                )

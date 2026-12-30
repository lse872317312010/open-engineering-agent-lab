import json
import os
import tempfile
import unittest
from pathlib import Path

from tools.workbench import paper_jansen_pwm_clock_evidence as m

ROOT = Path(__file__).resolve().parents[1]
ROW = next(
    r
    for r in json.loads((ROOT / "src/oeal/data/paper-experiments.json").read_text())["entries"]
    if r["doi"] == m.DOI
)


class JansenPWMPanelTests(unittest.TestCase):
    def test_wrong_entry(self):
        with self.assertRaises(ValueError):
            m.load_jansen_pwm_clock_projection(
                "/missing", m.RESULT_SHA, "/missing", dict(ROW, doi="other")
            )

    def test_wrong_result(self):
        with self.assertRaises(ValueError):
            m.load_jansen_pwm_clock_projection("/missing", "0" * 64, "/missing", ROW)

    @unittest.skipUnless(
        os.getenv("OEAL_JANSEN_PWM_RESULT") and os.getenv("OEAL_JANSEN_PDF"),
        "exact source and reviewed aggregate absent",
    )
    def test_actual(self):
        p = m.load_jansen_pwm_clock_projection(
            os.environ["OEAL_JANSEN_PWM_RESULT"], m.RESULT_SHA, os.environ["OEAL_JANSEN_PDF"], ROW
        )
        html = m.render_local_jansen_pwm_clock(p)
        for value in ("3.4 kHz", "106464", "19200", "18.172", "1.792", "3.915", "未定义", "未通过"):
            self.assertIn(value, html)
        self.assertNotIn(os.environ["OEAL_JANSEN_PDF"], html)
        with tempfile.TemporaryDirectory() as d:
            wrong = Path(d) / "wrong.pdf"
            wrong.write_bytes(b"wrong")
            with self.assertRaises(ValueError):
                m.load_jansen_pwm_clock_projection(
                    os.environ["OEAL_JANSEN_PWM_RESULT"], m.RESULT_SHA, wrong, ROW
                )

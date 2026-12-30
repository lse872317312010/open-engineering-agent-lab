import os
import tempfile
import unittest
from pathlib import Path

from tools.workbench import paper_qu_double_position_evidence as m


def row():
    return dict(
        doi=m.DOI,
        input_policy="operator_local",
        intake_cohort="frontier_dec30",
        entrypoint=dict(
            path=m.ENTRY, module="benchmarks.frontier_qu_double_position", sha256=m.CODE_SHA
        ),
    )


class QuPanelTests(unittest.TestCase):
    def test_wrong_catalog(self):
        bad = row()
        bad["entrypoint"]["sha256"] = "0" * 64
        with self.assertRaises(ValueError):
            m.load_qu_double_position_projection("/missing", m.RESULT_SHA, "/missing", bad)
        with self.assertRaises(ValueError):
            m.load_qu_double_position_projection(
                "/missing", m.RESULT_SHA, "/missing", dict(row(), doi="wrong")
            )

    def test_wrong_result(self):
        with self.assertRaises(ValueError):
            m.load_qu_double_position_projection("/missing", "0" * 64, "/missing", row())

    @unittest.skipUnless(
        os.getenv("OEAL_QU_RESULT") and os.getenv("OEAL_QU_PDF"),
        "exact authorized local result/source absent",
    )
    def test_actual(self):
        result = os.environ["OEAL_QU_RESULT"]
        pdf = os.environ["OEAL_QU_PDF"]
        data = m.load_qu_double_position_projection(result, m.RESULT_SHA, pdf, row())
        html = m.render_local_qu_double_position(data)
        self.assertEqual(html, m.render_local_qu_double_position(data))
        self.assertEqual(html.count("<tr>"), 26)
        for v in (
            "4202.88673",
            "53.53077",
            "13.5442",
            "11.9881",
            "24000",
            "4.256885",
            "1.213432",
            "12.0412",
            "未通过",
        ):
            self.assertIn(v, html)
        self.assertNotIn(pdf, html)
        self.assertNotIn(result, html)
        self.assertNotIn("<img", html)
        with tempfile.TemporaryDirectory() as tmp:
            wrong = Path(tmp) / "wrong.pdf"
            wrong.write_bytes(b"wrong")
            with self.assertRaises(ValueError):
                m.load_qu_double_position_projection(result, m.RESULT_SHA, wrong, row())
            wrong_result = Path(tmp) / "wrong.json"
            wrong_result.write_bytes(Path(result).read_bytes() + b" ")
            with self.assertRaises(ValueError):
                m.load_qu_double_position_projection(wrong_result, m.RESULT_SHA, pdf, row())

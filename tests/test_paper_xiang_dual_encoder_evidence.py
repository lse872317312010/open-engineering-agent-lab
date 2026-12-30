import os
import tempfile
import unittest
from pathlib import Path

from tools.workbench import paper_xiang_dual_encoder_evidence as m


def row():
    return dict(
        doi=m.DOI,
        intake_cohort="frontier_dec30",
        input_policy="operator_local",
        entrypoint=dict(
            path=m.ENTRY, module="benchmarks.frontier_xiang_dual_encoder", sha256=m.CODE_SHA
        ),
    )


class XiangDualEncoderPanelTest(unittest.TestCase):
    def test_wrong_catalog(self):
        for bad in (
            dict(row(), doi="10.3390/electronics15122722"),
            dict(row(), intake_cohort="fixed24"),
        ):
            with self.assertRaises(ValueError):
                m.load_xiang_dual_encoder_projection("/missing", m.RESULT_SHA, "/missing", bad)
        bad = row()
        bad["entrypoint"]["sha256"] = "0" * 64
        with self.assertRaises(ValueError):
            m.load_xiang_dual_encoder_projection("/missing", m.RESULT_SHA, "/missing", bad)

    def test_wrong_result(self):
        with self.assertRaises(ValueError):
            m.load_xiang_dual_encoder_projection("/missing", "0" * 64, "/missing", row())

    @unittest.skipUnless(
        os.getenv("OEAL_XIANG_DUAL_RESULT") and os.getenv("OEAL_XIANG_DUAL_PDF"),
        "exact operator-local aggregate/PDF absent",
    )
    def test_actual(self):
        result = os.environ["OEAL_XIANG_DUAL_RESULT"]
        pdf = os.environ["OEAL_XIANG_DUAL_PDF"]
        data = m.load_xiang_dual_encoder_projection(result, m.RESULT_SHA, pdf, row())
        html = m.render_local_xiang_dual_encoder(data)
        self.assertEqual(html, m.render_local_xiang_dual_encoder(data))
        self.assertEqual(html.count("<tr>"), 8)
        for value in (
            "48.0067",
            "-286.8622",
            "97.0045",
            "5.06466",
            "52.1666",
            "221.918996",
            "0.002590840",
            "0.000647718",
            "1000",
            "2000",
            "跨零",
            "减速器/红",
            "减速器/蓝",
        ):
            self.assertIn(value, html)
        self.assertNotIn(result, html)
        self.assertNotIn(pdf, html)
        self.assertNotIn("<img", html)
        with tempfile.TemporaryDirectory() as td:
            wrong = Path(td) / "wrong.pdf"
            wrong.write_bytes(b"wrong")
            with self.assertRaises(ValueError):
                m.load_xiang_dual_encoder_projection(result, m.RESULT_SHA, wrong, row())
            bad = Path(td) / "wrong.json"
            bad.write_bytes(Path(result).read_bytes() + b" ")
            with self.assertRaises(ValueError):
                m.load_xiang_dual_encoder_projection(bad, m.RESULT_SHA, pdf, row())
            alias = Path(td) / "alias.pdf"
            alias.symlink_to(Path(pdf).resolve())
            with self.assertRaises(ValueError):
                m.load_xiang_dual_encoder_projection(result, m.RESULT_SHA, alias, row())

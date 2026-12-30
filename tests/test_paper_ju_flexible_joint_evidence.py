import os
import tempfile
import unittest
from pathlib import Path

from tools.workbench import paper_ju_flexible_joint_evidence as m


def row():
    return dict(
        doi=m.DOI,
        intake_cohort="frontier_dec30",
        input_policy="operator_local",
        entrypoint=dict(
            path=m.ENTRY, module="benchmarks.frontier_ju_flexible_joint", sha256=m.CODE_SHA
        ),
    )


class JuFlexibleJointPanelTests(unittest.TestCase):
    def test_wrong_catalog(self):
        with self.assertRaises(ValueError):
            m.load_ju_flexible_joint_projection(
                "/missing", m.RESULT_SHA, "/missing", dict(row(), doi="wrong")
            )
        bad = row()
        bad["entrypoint"]["sha256"] = "0" * 64
        with self.assertRaises(ValueError):
            m.load_ju_flexible_joint_projection("/missing", m.RESULT_SHA, "/missing", bad)

    def test_wrong_result(self):
        with self.assertRaises(ValueError):
            m.load_ju_flexible_joint_projection("/missing", "0" * 64, "/missing", row())

    @unittest.skipUnless(
        os.getenv("OEAL_JU_RESULT") and os.getenv("OEAL_JU_PDF"),
        "exact operator-local source and aggregate absent",
    )
    def test_actual(self):
        result = os.environ["OEAL_JU_RESULT"]
        pdf = os.environ["OEAL_JU_PDF"]
        data = m.load_ju_flexible_joint_projection(result, m.RESULT_SHA, pdf, row())
        html = m.render_local_ju_flexible_joint(data)
        self.assertEqual(html, m.render_local_ju_flexible_joint(data))
        self.assertEqual(html.count("<tr>"), 12)
        for value in (
            "5/6",
            "0/6",
            "0.58892356",
            "4.362181e-09",
            "2.305396e-166",
            "0.888841",
            "5100",
            "未匹配",
            "蓝线是作者仿真新估计",
        ):
            self.assertIn(value, html)
        self.assertNotIn(result, html)
        self.assertNotIn(pdf, html)
        self.assertNotIn("<img", html)
        with tempfile.TemporaryDirectory() as td:
            wrong = Path(td) / "wrong.pdf"
            wrong.write_bytes(b"bad")
            with self.assertRaises(ValueError):
                m.load_ju_flexible_joint_projection(result, m.RESULT_SHA, wrong, row())
            bad = Path(td) / "wrong.json"
            bad.write_bytes(Path(result).read_bytes() + b" ")
            with self.assertRaises(ValueError):
                m.load_ju_flexible_joint_projection(bad, m.RESULT_SHA, pdf, row())
            alias = Path(td) / "alias.pdf"
            alias.symlink_to(Path(pdf).resolve())
            with self.assertRaises(ValueError):
                m.load_ju_flexible_joint_projection(result, m.RESULT_SHA, alias, row())

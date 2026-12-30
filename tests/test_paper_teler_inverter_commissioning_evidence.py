import os
import tempfile
import unittest
from pathlib import Path

from tools.workbench.paper_teler_inverter_commissioning_evidence import (
    DOI,
    PINS,
    PREV,
    RESULT,
    load_teler_inverter_commissioning_projection,
    render_local_teler_inverter_commissioning,
)


def row():
    return dict(
        doi=DOI,
        intake_cohort="frontier_dec30",
        input_policy="operator_local",
        entrypoint=dict(path=PREV, sha256=PINS[PREV]),
    )


class TelerICPanelTests(unittest.TestCase):
    def test_canonical_identity(self):
        with self.assertRaisesRegex(ValueError, "reviewed Teler"):
            load_teler_inverter_commissioning_projection(
                "missing", "missing", "missing", "0" * 64, row()
            )
        wrong = row()
        wrong["entrypoint"]["sha256"] = "0" * 64
        with self.assertRaisesRegex(ValueError, "canonical prior"):
            load_teler_inverter_commissioning_projection(
                "missing", "missing", "missing", RESULT, wrong
            )


@unittest.skipUnless(
    all(
        os.getenv(x)
        for x in ("OEAL_TELER_IC_SOURCE", "OEAL_TELER_IC_RESULT", "OEAL_TELER_IC_RECEIPT")
    ),
    "exact local Fig2 source and reviewed result/receipt absent",
)
class TelerICActual(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = Path(os.environ["OEAL_TELER_IC_SOURCE"]).resolve()
        cls.result = Path(os.environ["OEAL_TELER_IC_RESULT"]).resolve()
        cls.receipt = Path(os.environ["OEAL_TELER_IC_RECEIPT"]).resolve()

    def load(self, result=None, receipt=None, source=None):
        return load_teler_inverter_commissioning_projection(
            result or self.result, receipt or self.receipt, source or self.source, RESULT, row()
        )

    def test_actual_projection(self):
        p = self.load()
        page = render_local_teler_inverter_commissioning(p)
        self.assertEqual(page, render_local_teler_inverter_commissioning(self.load()))
        for s in (
            "Fig.10/11",
            "96 工况 / 4915",
            "28 个数值域停止",
            "3.87011–4.40552",
            "2.3933",
            "1.47553e-11",
            "0.00974409",
            "0.0483835",
            "无反向电流曲线",
            "Vdc 和 T 无法分别辨识",
            "不是 Bedetti",
            "未复现作者逆变器",
        ):
            self.assertIn(s, page)
        self.assertEqual(page.count("<tr>"), 111)
        for path in (self.source, self.result, self.receipt):
            self.assertNotIn(str(path), page)
        for token in ("<img", "<svg", "<script", "<polyline"):
            self.assertNotIn(token, page)

    def test_wrong_artifacts_and_source(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "wrong.json"
            p.write_bytes(self.result.read_bytes().replace(b"4915", b"4916", 1))
            with self.assertRaisesRegex(ValueError, "identity differs"):
                self.load(result=p)
            # Receipt includes the DOI and code hashes, not the filename.
            p.write_bytes(self.receipt.read_bytes().replace(b"10.2478", b"10.2479", 1))
            with self.assertRaisesRegex(ValueError, "identity differs"):
                self.load(receipt=p)
            root = Path(d) / "source"
            root.mkdir()
            (root / "article.pdf").symlink_to(self.source / "article.pdf")
            with self.assertRaisesRegex(ValueError, "linked or missing"):
                self.load(source=root)

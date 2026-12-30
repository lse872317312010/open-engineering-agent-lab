"""Exact Liu LPTN panel tests, read-only and source bound."""

import json
import os
import tempfile
import unittest
from pathlib import Path

from test_paper_lc_evidence import PanelParser

from benchmarks import frontier_liu_lptn as lptn
from tools.workbench.paper_liu_lptn_evidence import (
    DOI,
    ENTRY,
    REVIEWED_RESULT_SHA,
    _json,
    load_liu_lptn_projection,
    render_local_liu_lptn,
)


def row():
    return dict(
        doi=DOI,
        input_policy="operator_local",
        intake_cohort="frontier_dec30",
        entrypoint=dict(path=ENTRY, sha256=lptn.sha(Path(lptn.__file__).read_bytes())),
    )


class LiuPanelUnit(unittest.TestCase):
    def test_duplicate(self):
        with self.assertRaisesRegex(ValueError, "duplicate"):
            _json(b'{"a":1,"a":2}')

    def test_wrong_identity(self):
        with self.assertRaisesRegex(ValueError, "reviewed Liu LPTN result identity"):
            load_liu_lptn_projection("missing", "0" * 64, "missing", row())


@unittest.skipUnless(
    os.getenv("OEAL_LIU_LPTN_ROOT") and os.getenv("OEAL_LIU_LPTN_RESULT"),
    "exact source and reviewed aggregate required",
)
class LiuPanelActual(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = Path(os.environ["OEAL_LIU_LPTN_ROOT"]).resolve()
        cls.result = Path(os.environ["OEAL_LIU_LPTN_RESULT"]).resolve()

    def load(self):
        return load_liu_lptn_projection(self.result, REVIEWED_RESULT_SHA, self.source, row())

    def test_actual_panel(self):
        p = self.load()
        page = render_local_liu_lptn(p)
        self.assertEqual(page, render_local_liu_lptn(self.load()))
        for s in (
            "97725",
            "16 份记录",
            "原 CSV 没有时间戳",
            "2.84217e-14",
            "1284",
            "1.316210",
            "3.066439",
            "15.003693",
            "49.073425",
            "311.76",
            "9个偏离",
            "2个受留出",
            "7个受排除",
            "12.116009",
            "不宣称数据泄漏解释论文指标",
            "未独立硬件验证",
        ):
            self.assertIn(s, page)
        self.assertEqual(page.count("<tr>"), 38)
        self.assertNotIn("<img", page)
        self.assertNotIn("<polyline", page)
        self.assertNotIn(str(self.source), page)
        parser = PanelParser()
        parser.feed('<article id="liu-lptn">' + page + "</article>")
        self.assertEqual(parser.panels, ["liu-lptn"])
        self.assertFalse(parser.active)

    def test_wrong_code_resealed_result(self):
        bad = row()
        bad["entrypoint"]["sha256"] = "0" * 64
        with self.assertRaisesRegex(ValueError, "entrypoint bytes"):
            load_liu_lptn_projection(self.result, REVIEWED_RESULT_SHA, self.source, bad)
        r = json.loads(self.result.read_bytes())
        r["source_lstm_weights_recovered"] = True
        raw = (json.dumps(r, sort_keys=True, allow_nan=False) + "\n").encode()
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "wrong.json"
            p.write_bytes(raw)
            with self.assertRaisesRegex(ValueError, "aggregate result identity"):
                load_liu_lptn_projection(p, REVIEWED_RESULT_SHA, self.source, row())
            with self.assertRaisesRegex(ValueError, "reviewed Liu LPTN result identity"):
                load_liu_lptn_projection(p, lptn.sha(raw), self.source, row())

    def test_wrong_linked_source(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d)
            with self.assertRaisesRegex(ValueError, "wrong Liu LPTN source identity"):
                load_liu_lptn_projection(self.result, REVIEWED_RESULT_SHA, p, row())
            link = p / "linked"
            link.symlink_to(self.source, target_is_directory=True)
            with self.assertRaisesRegex(ValueError, "linked or invalid Liu LPTN source root"):
                load_liu_lptn_projection(self.result, REVIEWED_RESULT_SHA, link, row())

"""Reviewed Lin HY local aggregate, identity/domain negatives."""

import json
import os
import tempfile
import unittest
from pathlib import Path

from test_paper_lc_evidence import PanelParser

from benchmarks import frontier_lin_hybrid_observer as lin
from tools.workbench.paper_lin_hybrid_observer_evidence import (
    DOI,
    ENTRY,
    REVIEWED_CODE_SHA,
    REVIEWED_RESULT_SHA,
    _json,
    load_lin_hybrid_projection,
    render_local_lin_hybrid,
)


def row():
    return dict(
        doi=DOI,
        input_policy="bundled",
        intake_cohort="frontier_dec30",
        entrypoint=dict(path=ENTRY, sha256=REVIEWED_CODE_SHA),
    )


class LinPanelUnit(unittest.TestCase):
    def test_wrong_hash_and_duplicate(self):
        with self.assertRaisesRegex(ValueError, "duplicate"):
            _json(b'{"a":1,"a":2}')
        with self.assertRaisesRegex(ValueError, "reviewed Lin HY result identity"):
            load_lin_hybrid_projection("missing", "0" * 64, row())

    def test_wrong_catalog(self):
        r = row()
        r["doi"] = "wrong"
        with self.assertRaisesRegex(ValueError, "catalog"):
            load_lin_hybrid_projection("missing", REVIEWED_RESULT_SHA, r)
        r = row()
        r["entrypoint"]["sha256"] = "0" * 64
        with self.assertRaisesRegex(ValueError, "entrypoint bytes"):
            load_lin_hybrid_projection("missing", REVIEWED_RESULT_SHA, r)


@unittest.skipUnless(os.getenv("OEAL_LIN_HY_RESULT"), "reviewed Lin HY result required")
class LinPanelActual(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.result = Path(os.environ["OEAL_LIN_HY_RESULT"]).resolve()

    def load(self):
        return load_lin_hybrid_projection(self.result, REVIEWED_RESULT_SHA, row())

    def test_actual_panel(self):
        page = render_local_lin_hybrid(self.load())
        self.assertEqual(page, render_local_lin_hybrid(self.load()))
        for s in (
            "NDA",
            "1440",
            "1080",
            "22944",
            ".000660071",
            "4.08944e-05",
            "0.000145484",
            "0.000146991",
            "1.78726e-06",
            "87.2957",
            "54.3327",
            "0.0336795",
            "16.5858",
            "18.5 µs",
            "21.2766%",
            "并非隐式梯形",
            "未取得精确原论文 PDF 字节",
            "未接入 FOC",
            "不宣称原实验或独立硬件验证",
        ):
            self.assertIn(s, page)
        self.assertEqual(page.count("<tr>"), 108)
        self.assertNotIn(str(self.result), page)
        self.assertNotIn("<img", page)
        self.assertNotIn("<polyline", page)
        parser = PanelParser()
        parser.feed('<article id="lin-hy">' + page + "</article>")
        self.assertEqual(parser.panels, ["lin-hy"])
        self.assertFalse(parser.active)

    def test_resealed_result(self):
        r = json.loads(self.result.read_bytes())
        r["original_data"] = True
        raw = (json.dumps(r, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "wrong.json"
            p.write_bytes(raw)
            with self.assertRaisesRegex(ValueError, "aggregate result identity"):
                load_lin_hybrid_projection(p, REVIEWED_RESULT_SHA, row())
            with self.assertRaisesRegex(ValueError, "reviewed Lin HY result identity"):
                load_lin_hybrid_projection(p, lin.sha(raw), row())

    def test_linked_result(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "linked.json"
            p.symlink_to(self.result)
            with self.assertRaises(ValueError):
                load_lin_hybrid_projection(p, REVIEWED_RESULT_SHA, row())

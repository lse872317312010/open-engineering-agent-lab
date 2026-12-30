"""Reviewed Ma ARR local output panel, identity and HTML negatives."""

import json
import os
import tempfile
import unittest
from pathlib import Path

from test_paper_lc_evidence import PanelParser

from benchmarks import frontier_ma_arr as ma
from tools.workbench.paper_ma_arr_evidence import (
    DOI,
    ENTRY,
    REVIEWED_CODE_SHA,
    REVIEWED_RESULT_SHA,
    _json,
    load_ma_arr_projection,
    render_local_ma_arr,
)


def row():
    return dict(
        doi=DOI,
        input_policy="bundled",
        intake_cohort="frontier_dec30",
        entrypoint=dict(path=ENTRY, sha256=REVIEWED_CODE_SHA),
    )


class MaPanelUnit(unittest.TestCase):
    def test_duplicate_and_wrong_hash(self):
        with self.assertRaisesRegex(ValueError, "duplicate"):
            _json(b'{"a":1,"a":2}')
        with self.assertRaisesRegex(ValueError, "reviewed Ma ARR result identity"):
            load_ma_arr_projection("missing", "0" * 64, row())

    def test_wrong_catalog(self):
        r = row()
        r["doi"] = "wrong"
        with self.assertRaisesRegex(ValueError, "catalog"):
            load_ma_arr_projection("missing", REVIEWED_RESULT_SHA, r)
        r = row()
        r["entrypoint"]["sha256"] = "0" * 64
        with self.assertRaisesRegex(ValueError, "entrypoint bytes"):
            load_ma_arr_projection("missing", REVIEWED_RESULT_SHA, r)


@unittest.skipUnless(os.getenv("OEAL_MA_ARR_RESULT"), "reviewed Ma ARR aggregate required")
class MaPanelActual(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.result = Path(os.environ["OEAL_MA_ARR_RESULT"]).resolve()

    def load(self):
        return load_ma_arr_projection(self.result, REVIEWED_RESULT_SHA, row())

    def test_actual_panel(self):
        p = self.load()
        page = render_local_ma_arr(p)
        self.assertEqual(page, render_local_ma_arr(self.load()))
        for x in (
            "2400",
            "344",
            "8.88178e-16",
            "4.2153e-11",
            "5760",
            "11520",
            "3669",
            "0.221083",
            "0.161211",
            "0.134604",
            "未取得论文 VOR 字节",
            "非单位不变",
            "不宣称原闭环或独立硬件验证",
            "未取得作者原电压",
        ):
            self.assertIn(x, page)
        self.assertEqual(page.count("<tr>"), 296)
        self.assertNotIn("<img", page)
        self.assertNotIn("<polyline", page)
        self.assertNotIn(str(self.result), page)
        parser = PanelParser()
        parser.feed('<article id="ma-arr">' + page + "</article>")
        self.assertEqual(parser.panels, ["ma-arr"])
        self.assertFalse(parser.active)

    def test_resealed_and_wrong_file(self):
        r = json.loads(self.result.read_bytes())
        r["source_binary"] = True
        raw = (json.dumps(r, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "wrong.json"
            p.write_bytes(raw)
            with self.assertRaisesRegex(ValueError, "aggregate result identity"):
                load_ma_arr_projection(p, REVIEWED_RESULT_SHA, row())
            with self.assertRaisesRegex(ValueError, "reviewed Ma ARR result identity"):
                load_ma_arr_projection(p, ma.sha(raw), row())

    def test_linked_result(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "linked.json"
            p.symlink_to(self.result)
            with self.assertRaises(ValueError):
                load_ma_arr_projection(p, REVIEWED_RESULT_SHA, row())

"""Exact private Hall panel identity, no decoder dependency."""

import json
import os
import tempfile
import unittest
from pathlib import Path

from test_paper_lc_evidence import PanelParser

from benchmarks import frontier_zhang_hall as hall
from tools.workbench.paper_zhang_hall_evidence import (
    DOI,
    ENTRY,
    REVIEWED_CODE_SHA,
    REVIEWED_RESULT_SHA,
    _json,
    load_zhang_hall_projection,
    render_local_zhang_hall,
)


def row():
    return dict(
        doi=DOI,
        input_policy="operator_local",
        intake_cohort="frontier_dec30",
        entrypoint=dict(path=ENTRY, sha256=REVIEWED_CODE_SHA),
    )


class HallPanelUnit(unittest.TestCase):
    def test_wrong_hash_and_duplicate(self):
        with self.assertRaisesRegex(ValueError, "duplicate"):
            _json(b'{"a":1,"a":2}')
        with self.assertRaisesRegex(ValueError, "reviewed Zhang Hall result identity"):
            load_zhang_hall_projection("missing", "0" * 64, "missing", row())

    def test_wrong_catalog(self):
        x = row()
        x["doi"] = "wrong"
        with self.assertRaisesRegex(ValueError, "catalog"):
            load_zhang_hall_projection("missing", REVIEWED_RESULT_SHA, "missing", x)
        x = row()
        x["entrypoint"]["sha256"] = "0" * 64
        with self.assertRaisesRegex(ValueError, "entrypoint bytes"):
            load_zhang_hall_projection("missing", REVIEWED_RESULT_SHA, "missing", x)


@unittest.skipUnless(
    os.getenv("OEAL_ZHANG_HALL_PDF") and os.getenv("OEAL_ZHANG_HALL_RESULT"),
    "reviewed PDF and exact result required",
)
class HallPanelActual(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pdf = Path(os.environ["OEAL_ZHANG_HALL_PDF"]).resolve()
        cls.result = Path(os.environ["OEAL_ZHANG_HALL_RESULT"]).resolve()

    def load(self):
        return load_zhang_hall_projection(self.result, REVIEWED_RESULT_SHA, self.pdf, row())

    def test_actual_panel(self):
        page = render_local_zhang_hall(self.load())
        self.assertEqual(page, render_local_zhang_hall(self.load()))
        for x in (
            "55400",
            "264",
            "3.28626e-14",
            "8.23785e-13",
            "5.355107",
            "5.073974–5.636239",
            "9.857294",
            "5.94509",
            "3.56706",
            "2.1356",
            "13595.8",
            "4.6/4.8 ms",
            "6.45 µs",
            "不是实测误差棒",
            "不宣称独立闭环或硬件验证",
            "不是 PMSM 动态仿真",
        ):
            self.assertIn(x, page)
        self.assertEqual(page.count("<tr>"), 29)
        self.assertNotIn(str(self.pdf), page)
        self.assertNotIn(str(self.result), page)
        self.assertNotIn("<img", page)
        self.assertNotIn("<polyline", page)
        parser = PanelParser()
        parser.feed('<article id="zhang-hall">' + page + "</article>")
        self.assertEqual(parser.panels, ["zhang-hall"])
        self.assertFalse(parser.active)

    def test_resealed_result(self):
        r = json.loads(self.result.read_bytes())
        r["original_raw_data"] = True
        raw = (json.dumps(r, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "wrong.json"
            p.write_bytes(raw)
            with self.assertRaisesRegex(ValueError, "aggregate result identity"):
                load_zhang_hall_projection(p, REVIEWED_RESULT_SHA, self.pdf, row())
            with self.assertRaisesRegex(ValueError, "reviewed Zhang Hall result identity"):
                load_zhang_hall_projection(p, hall.sha(raw), self.pdf, row())

    def test_linked_wrong_pdf(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "wrong.pdf"
            p.write_bytes(b"wrong")
            with self.assertRaisesRegex(ValueError, "exact Zhang"):
                load_zhang_hall_projection(self.result, REVIEWED_RESULT_SHA, p, row())
            p = Path(d) / "linked.pdf"
            p.symlink_to(self.pdf)
            with self.assertRaisesRegex(ValueError, "exact Zhang"):
                load_zhang_hall_projection(self.result, REVIEWED_RESULT_SHA, p, row())

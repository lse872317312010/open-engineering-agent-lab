"""Read-only exact reviewed Teler panel identity and actual source-derived values."""

import json
import os
import tempfile
import unittest
from pathlib import Path

from test_paper_lc_evidence import PanelParser

from benchmarks import frontier_teler_current_estimators as teler
from tools.workbench.paper_teler_current_estimators_evidence import (
    DOI,
    ENTRY,
    REVIEWED_CODE_SHA,
    REVIEWED_RESULT_SHA,
    _json,
    load_teler_current_projection,
    render_local_teler_current,
)


def row():
    return dict(
        doi=DOI,
        input_policy="operator_local",
        intake_cohort="frontier_dec30",
        entrypoint=dict(path=ENTRY, sha256=REVIEWED_CODE_SHA),
    )


class TelerPanelUnit(unittest.TestCase):
    def test_identity_and_duplicates(self):
        with self.assertRaisesRegex(ValueError, "duplicate"):
            _json(b'{"a":1,"a":2}')
        with self.assertRaisesRegex(ValueError, "reviewed Teler result identity"):
            load_teler_current_projection("missing", "0" * 64, "missing", row())

    def test_wrong_catalog(self):
        r = row()
        r["doi"] = "wrong"
        with self.assertRaisesRegex(ValueError, "catalog"):
            load_teler_current_projection("missing", REVIEWED_RESULT_SHA, "missing", r)
        r = row()
        r["entrypoint"]["sha256"] = "0" * 64
        with self.assertRaisesRegex(ValueError, "entrypoint bytes"):
            load_teler_current_projection("missing", REVIEWED_RESULT_SHA, "missing", r)


@unittest.skipUnless(
    os.getenv("OEAL_TELER_PDF") and os.getenv("OEAL_TELER_RESULT"),
    "exact reviewed PDF and result needed",
)
class TelerPanelActual(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pdf = Path(os.environ["OEAL_TELER_PDF"]).resolve()
        cls.result = Path(os.environ["OEAL_TELER_RESULT"]).resolve()

    def load(self):
        return load_teler_current_projection(self.result, REVIEWED_RESULT_SHA, self.pdf, row())

    def test_actual_panel(self):
        p = self.load()
        page = render_local_teler_current(p)
        self.assertEqual(page, render_local_teler_current(self.load()))
        for s in (
            "150条彩柱",
            "36/36",
            "3.66667",
            "3.58273–3.75182",
            "4000",
            "960",
            "4.13968e-08",
            "6.63382e-12",
            "8.57698e-12",
            "5.11591e-13",
            "25835",
            "拒绝前缀",
            "0.0316865",
            "0.365671",
            "0.120562",
            "1889.82",
            "6813.85",
            "不是实测误差棒",
            "不是假造作者 LUT",
            "不宣称原 CSCL/SCL 闭环复现或独立硬件验证",
        ):
            self.assertIn(s, page)
        self.assertEqual(page.count("<tr>"), 118)
        self.assertNotIn(str(self.pdf), page)
        self.assertNotIn(str(self.result), page)
        self.assertNotIn("<img", page)
        self.assertNotIn("<polyline", page)
        parser = PanelParser()
        parser.feed('<article id="teler">' + page + "</article>")
        self.assertEqual(parser.panels, ["teler"])
        self.assertFalse(parser.active)

    def test_resealed_result(self):
        r = json.loads(self.result.read_bytes())
        r["source_original_lut"] = True
        raw = (json.dumps(r, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "wrong.json"
            p.write_bytes(raw)
            with self.assertRaisesRegex(ValueError, "aggregate result identity"):
                load_teler_current_projection(p, REVIEWED_RESULT_SHA, self.pdf, row())
            with self.assertRaisesRegex(ValueError, "reviewed Teler result identity"):
                load_teler_current_projection(p, teler.sha(raw), self.pdf, row())

    def test_linked_wrong_source(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "wrong.pdf"
            p.write_bytes(b"wrong")
            with self.assertRaisesRegex(ValueError, "exact Teler"):
                load_teler_current_projection(self.result, REVIEWED_RESULT_SHA, p, row())
            p = Path(d) / "linked.pdf"
            p.symlink_to(self.pdf)
            with self.assertRaisesRegex(ValueError, "exact Teler"):
                load_teler_current_projection(self.result, REVIEWED_RESULT_SHA, p, row())

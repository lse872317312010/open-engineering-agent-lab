"""Exact reviewed Wohlleben panel tests."""

import json
import os
import tempfile
import unittest
from pathlib import Path

from test_paper_lc_evidence import PanelParser

from benchmarks import frontier_wohlleben_fourbar as fourbar
from tools.workbench.paper_wohlleben_fourbar_evidence import (
    DOI,
    ENTRY,
    REVIEWED_RESULT_SHA,
    _json,
    load_wohlleben_fourbar_projection,
    render_local_wohlleben_fourbar,
)


def row():
    return dict(
        doi=DOI,
        input_policy="operator_local",
        intake_cohort="frontier_dec30",
        entrypoint=dict(path=ENTRY, sha256=fourbar.sha(Path(fourbar.__file__).read_bytes())),
    )


class WohllebenPanelUnit(unittest.TestCase):
    def test_duplicate_json(self):
        with self.assertRaisesRegex(ValueError, "duplicate"):
            _json(b'{"a":1,"a":2}')

    def test_wrong_reviewed_result(self):
        with self.assertRaisesRegex(ValueError, "reviewed Wohlleben result identity"):
            load_wohlleben_fourbar_projection("missing", "0" * 64, "missing", row())


@unittest.skipUnless(
    os.getenv("OEAL_WOHLLEBEN_ROOT") and os.getenv("OEAL_WOHLLEBEN_RESULT"),
    "actual exact local source and reviewed result required",
)
class WohllebenPanelActual(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = Path(os.environ["OEAL_WOHLLEBEN_ROOT"]).resolve()
        cls.result = Path(os.environ["OEAL_WOHLLEBEN_RESULT"]).resolve()

    def load(self):
        return load_wohlleben_fourbar_projection(
            self.result, REVIEWED_RESULT_SHA, self.source, row()
        )

    def test_actual_panel(self):
        p = self.load()
        page = render_local_wohlleben_fourbar(p)
        self.assertEqual(page, render_local_wohlleben_fourbar(self.load()))
        for s in (
            "149963",
            "19 个实测",
            "2.69 mA/count",
            "176291.84",
            "3526.302035",
            "2.553971",
            "2035.849596",
            "2.403982",
            "1996",
            "19836",
            "0.915867",
            "4.979183",
            "0.656703",
            "未恢复原作者 GPR/Neweul 模型",
            "未独立硬件验证",
        ):
            self.assertIn(s, page)
        self.assertEqual(page.count("<tr>"), 50)
        self.assertNotIn("<img", page)
        self.assertNotIn("<polyline", page)
        self.assertNotIn(str(self.source), page)
        self.assertNotIn("output_empty-Sine", page)
        parser = PanelParser()
        parser.feed('<article id="wohlleben">' + page + "</article>")
        self.assertEqual(parser.panels, ["wohlleben"])
        self.assertFalse(parser.active)

    def test_wrong_code_resealed_result(self):
        bad = row()
        bad["entrypoint"]["sha256"] = "0" * 64
        with self.assertRaisesRegex(ValueError, "entrypoint bytes"):
            load_wohlleben_fourbar_projection(self.result, REVIEWED_RESULT_SHA, self.source, bad)
        r = json.loads(self.result.read_bytes())
        r["original_model_recovered"] = True
        raw = (json.dumps(r, sort_keys=True, allow_nan=False) + "\n").encode()
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "bad.json"
            p.write_bytes(raw)
            with self.assertRaisesRegex(ValueError, "aggregate result identity"):
                load_wohlleben_fourbar_projection(p, REVIEWED_RESULT_SHA, self.source, row())
            with self.assertRaisesRegex(ValueError, "reviewed Wohlleben result identity"):
                load_wohlleben_fourbar_projection(p, fourbar.sha(raw), self.source, row())

    def test_wrong_and_linked_source(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d)
            with self.assertRaisesRegex(ValueError, "wrong Wohlleben source identity"):
                load_wohlleben_fourbar_projection(self.result, REVIEWED_RESULT_SHA, p, row())
            link = p / "linked"
            link.symlink_to(self.source, target_is_directory=True)
            with self.assertRaisesRegex(ValueError, "linked or invalid Wohlleben source root"):
                load_wohlleben_fourbar_projection(self.result, REVIEWED_RESULT_SHA, link, row())

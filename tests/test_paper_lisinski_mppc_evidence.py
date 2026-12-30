"""Exact local Lisiński aggregate projection and negative bindings."""

import json
import os
import tempfile
import unittest
from pathlib import Path

from test_paper_lc_evidence import PanelParser

from benchmarks import frontier_lisinski_mppc as mppc
from tools.workbench.paper_lisinski_mppc_evidence import (
    DOI,
    ENTRY,
    REVIEWED_RESULT_SHA,
    _json,
    load_lisinski_mppc_projection,
    render_local_lisinski_mppc,
)


def row():
    return dict(
        doi=DOI,
        input_policy="operator_local",
        intake_cohort="frontier_dec30",
        entrypoint=dict(path=ENTRY, sha256=mppc.sha(Path(mppc.__file__).read_bytes())),
    )


class LisinskiPanelUnit(unittest.TestCase):
    def test_duplicate(self):
        with self.assertRaisesRegex(ValueError, "duplicate"):
            _json(b'{"a":1,"a":2}')

    def test_wrong_reviewed_result(self):
        with self.assertRaisesRegex(ValueError, "reviewed Lisiński result identity"):
            load_lisinski_mppc_projection("missing", "0" * 64, "missing", row())


@unittest.skipUnless(
    os.getenv("OEAL_LISINSKI_PDF") and os.getenv("OEAL_LISINSKI_RESULT"),
    "exact local source and reviewed aggregate required",
)
class LisinskiPanelActual(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pdf = Path(os.environ["OEAL_LISINSKI_PDF"]).resolve()
        cls.result = Path(os.environ["OEAL_LISINSKI_RESULT"]).resolve()

    def load(self):
        return load_lisinski_mppc_projection(self.result, REVIEWED_RESULT_SHA, self.pdf, row())

    def test_actual_panel(self):
        p = self.load()
        page = render_local_lisinski_mppc(p)
        self.assertEqual(page, render_local_lisinski_mppc(self.load()))
        for x in (
            "7200",
            "27 个状态",
            "0.779528",
            "258.635",
            "216.47",
            "0.500678",
            "0.167012",
            "0.235367",
            "0.349089",
            "159",
            "97.497373",
            "108.611381",
            "0.4387",
            "未独立硬件验证",
            "作者真实时序与归一化尚未确认",
            "不是作者位置扫频闭环",
        ):
            self.assertIn(x, page)
        self.assertEqual(page.count("<tr>"), 24)
        self.assertNotIn("<img", page)
        self.assertNotIn("<polyline", page)
        self.assertNotIn(str(self.pdf), page)
        parser = PanelParser()
        parser.feed('<article id="lisinski">' + page + "</article>")
        self.assertEqual(parser.panels, ["lisinski"])
        self.assertFalse(parser.active)

    def test_wrong_code_and_resealed_result(self):
        bad = row()
        bad["entrypoint"]["sha256"] = "0" * 64
        with self.assertRaisesRegex(ValueError, "entrypoint bytes"):
            load_lisinski_mppc_projection(self.result, REVIEWED_RESULT_SHA, self.pdf, bad)
        r = json.loads(self.result.read_bytes())
        r["author_epoch_confirmed"] = True
        raw = (json.dumps(r, sort_keys=True, allow_nan=False) + "\n").encode()
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "false.json"
            p.write_bytes(raw)
            with self.assertRaisesRegex(ValueError, "aggregate result identity"):
                load_lisinski_mppc_projection(p, REVIEWED_RESULT_SHA, self.pdf, row())
            with self.assertRaisesRegex(ValueError, "reviewed Lisiński result identity"):
                load_lisinski_mppc_projection(p, mppc.sha(raw), self.pdf, row())

    def test_wrong_and_linked_pdf(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "bad.pdf"
            p.write_bytes(b"%PDF-wrong")
            with self.assertRaisesRegex(ValueError, "wrong Lisiński exact publisher"):
                load_lisinski_mppc_projection(self.result, REVIEWED_RESULT_SHA, p, row())
            link = Path(d) / "linked.pdf"
            link.symlink_to(self.pdf)
            with self.assertRaisesRegex(ValueError, "wrong Lisiński exact publisher"):
                load_lisinski_mppc_projection(self.result, REVIEWED_RESULT_SHA, link, row())

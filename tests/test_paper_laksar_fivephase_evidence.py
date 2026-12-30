"""Laksar local aggregate panel tests using reviewed result and exact assets."""

import json
import os
import tempfile
import unittest
from pathlib import Path

from test_paper_lc_evidence import PanelParser

from benchmarks import frontier_laksar_fivephase as laksar
from tools.workbench.paper_laksar_fivephase_evidence import (
    DOI,
    ENTRY,
    REVIEWED_RESULT_SHA,
    _json,
    load_laksar_fivephase_projection,
    render_local_laksar_fivephase,
)


def row():
    return dict(
        doi=DOI,
        input_policy="operator_local",
        intake_cohort="frontier_dec30",
        entrypoint=dict(path=ENTRY, sha256=laksar.sha(Path(laksar.__file__).read_bytes())),
    )


class LaksarEvidenceUnitTests(unittest.TestCase):
    def test_duplicate(self):
        with self.assertRaisesRegex(ValueError, "duplicate"):
            _json(b'{"a":1,"a":2}')

    def test_wrong_identity_before_files(self):
        with self.assertRaisesRegex(ValueError, "reviewed Laksar result identity"):
            load_laksar_fivephase_projection("missing", "0" * 64, "missing", row())


@unittest.skipUnless(
    os.getenv("OEAL_LAKSAR_EVIDENCE_SOURCE") and os.getenv("OEAL_LAKSAR_EVIDENCE_RESULT"),
    "exact local source and reviewed result required",
)
class LaksarEvidenceActualTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = Path(os.environ["OEAL_LAKSAR_EVIDENCE_SOURCE"]).resolve()
        cls.result = Path(os.environ["OEAL_LAKSAR_EVIDENCE_RESULT"]).resolve()

    def load(self):
        return load_laksar_fivephase_projection(
            self.result, REVIEWED_RESULT_SHA, self.source, row()
        )

    def test_actual_aggregate_panel(self):
        p = self.load()
        page = render_local_laksar_fivephase(p)
        self.assertEqual(page, render_local_laksar_fivephase(self.load()))
        for s in (
            "12 个核对",
            "683400",
            "616088",
            "67312",
            "65020",
            "141108",
            "78070/551068",
            "115855",
            "8744.76",
            "1.52746e-06",
            "1391",
            "810",
            "13.567630",
            "2.586651",
            "180.749578",
            "未计算完整波形归档 MD5",
            "物理 DAC 比例未知",
            "Tek000 未绑定原文 Fig.10",
            "未独立硬件验证",
        ):
            self.assertIn(s, page)
        self.assertEqual(page.count("<tr>"), 3)
        self.assertNotIn("<img", page)
        self.assertNotIn("<polyline", page)
        self.assertNotIn(str(self.source), page)
        parser = PanelParser()
        parser.feed('<article id="laksar">' + page + "</article>")
        self.assertEqual(parser.panels, ["laksar"])
        self.assertFalse(parser.active)

    def test_wrong_code_and_resealed_result(self):
        bad = row()
        bad["entrypoint"]["sha256"] = "0" * 64
        with self.assertRaisesRegex(ValueError, "entrypoint bytes"):
            load_laksar_fivephase_projection(self.result, REVIEWED_RESULT_SHA, self.source, bad)
        r = json.loads(self.result.read_bytes())
        r["scope_point_identity_confirmed"] = True
        raw = (json.dumps(r, sort_keys=True, allow_nan=False) + "\n").encode()
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "false.json"
            p.write_bytes(raw)
            with self.assertRaisesRegex(ValueError, "aggregate result identity"):
                load_laksar_fivephase_projection(p, REVIEWED_RESULT_SHA, self.source, row())
            with self.assertRaisesRegex(ValueError, "reviewed Laksar result identity"):
                load_laksar_fivephase_projection(p, laksar.sha(raw), self.source, row())

    def test_wrong_and_linked_source(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d)
            with self.assertRaisesRegex(ValueError, "wrong source identity"):
                load_laksar_fivephase_projection(self.result, REVIEWED_RESULT_SHA, p, row())
            link = p / "linked"
            link.symlink_to(self.source, target_is_directory=True)
            with self.assertRaisesRegex(ValueError, "linked or invalid Laksar source"):
                load_laksar_fivephase_projection(self.result, REVIEWED_RESULT_SHA, link, row())

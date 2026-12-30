"""Sorrentino exact aggregate panel, no optional decoder required."""

import json
import os
import tempfile
import unittest
from pathlib import Path

from test_paper_lc_evidence import PanelParser

from benchmarks import frontier_sorrentino_friction as fr
from tools.workbench.paper_sorrentino_friction_evidence import (
    DOI,
    ENTRY,
    REVIEWED_RESULT_SHA,
    _json,
    load_sorrentino_friction_projection,
    render_local_sorrentino_friction,
)


def row():
    return dict(
        doi=DOI,
        input_policy="operator_local",
        intake_cohort="frontier_dec30",
        entrypoint=dict(path=ENTRY, sha256=fr.sha(Path(fr.__file__).read_bytes())),
    )


class SorrentinoPanelUnit(unittest.TestCase):
    def test_duplicate(self):
        with self.assertRaisesRegex(ValueError, "duplicate"):
            _json(b'{"a":1,"a":2}')

    def test_wrong_identity(self):
        with self.assertRaisesRegex(ValueError, "reviewed Sorrentino result identity"):
            load_sorrentino_friction_projection("missing", "0" * 64, "missing", row())


@unittest.skipUnless(
    os.getenv("OEAL_SORRENTINO_ROOT") and os.getenv("OEAL_SORRENTINO_RESULT"),
    "exact source and reviewed aggregate required",
)
class SorrentinoPanelActual(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = Path(os.environ["OEAL_SORRENTINO_ROOT"]).resolve()
        cls.result = Path(os.environ["OEAL_SORRENTINO_RESULT"]).resolve()

    def load(self):
        return load_sorrentino_friction_projection(
            self.result, REVIEWED_RESULT_SHA, self.source, row()
        )

    def test_actual_panel(self):
        p = self.load()
        page = render_local_sorrentino_friction(p)
        self.assertEqual(page, render_local_sorrentino_friction(self.load()))
        for s in (
            "120629",
            "43 个块",
            "779 个历史窗",
            "4.307354",
            "-160.172642",
            "-160.258128",
            "0.240842",
            "1.675319",
            "17.816823",
            "59790",
            "102.965872",
            "93.355196",
            "38.919819",
            "350 epochs",
            "公开配置 700",
            "2000 个实际状态",
            "独立关节载荷真值",
            "未独立硬件验证",
        ):
            self.assertIn(s, page)
        self.assertEqual(page.count("<tr>"), 9)
        self.assertNotIn("<img", page)
        self.assertNotIn("<polyline", page)
        self.assertNotIn(str(self.source), page)
        parser = PanelParser()
        parser.feed('<article id="sorrentino">' + page + "</article>")
        self.assertEqual(parser.panels, ["sorrentino"])
        self.assertFalse(parser.active)

    def test_wrong_code_resealed_result(self):
        bad = row()
        bad["entrypoint"]["sha256"] = "0" * 64
        with self.assertRaisesRegex(ValueError, "entrypoint bytes"):
            load_sorrentino_friction_projection(self.result, REVIEWED_RESULT_SHA, self.source, bad)
        r = json.loads(self.result.read_bytes())
        r["original_joint_torque_recovered"] = True
        raw = (json.dumps(r, sort_keys=True, allow_nan=False) + "\n").encode()
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "wrong.json"
            p.write_bytes(raw)
            with self.assertRaisesRegex(ValueError, "aggregate result identity"):
                load_sorrentino_friction_projection(p, REVIEWED_RESULT_SHA, self.source, row())
            with self.assertRaisesRegex(ValueError, "reviewed Sorrentino result identity"):
                load_sorrentino_friction_projection(p, fr.sha(raw), self.source, row())

    def test_wrong_linked_source(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d)
            with self.assertRaisesRegex(ValueError, "wrong Sorrentino source identity"):
                load_sorrentino_friction_projection(self.result, REVIEWED_RESULT_SHA, p, row())
            link = p / "linked"
            link.symlink_to(self.source, target_is_directory=True)
            with self.assertRaisesRegex(ValueError, "linked or invalid Sorrentino source root"):
                load_sorrentino_friction_projection(self.result, REVIEWED_RESULT_SHA, link, row())

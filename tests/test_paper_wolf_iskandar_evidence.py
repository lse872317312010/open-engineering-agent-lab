"""Exact derived Wolf/Iskandar local panel identity and scope guards."""

import copy
import json
import tempfile
import unittest
from pathlib import Path

from benchmarks import frontier_wolf_iskandar_friction as source
from tools.workbench import paper_wolf_iskandar_evidence as panel


def row():
    return dict(
        doi=panel.DOI,
        input_policy="bundled",
        source_status="indexed_exact_text_transcription",
        intake_cohort="frontier_dec30",
        cohort_ref=None,
        entrypoint=dict(path=panel.ENTRY, module=panel.MODULE, sha256=panel.CODE_SHA),
    )


class WolfPanelTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.raw = source.canonical(source.run())
        cls.result = json.loads(cls.raw)

    def test_projection_and_render_semantics(self):
        panel._bind(row())
        self.assertEqual(panel._digest(self.raw), panel.RESULT_SHA)
        panel._validate(self.result)
        p = dict(report=self.result, result_sha=panel.RESULT_SHA, code_sha=panel.CODE_SHA)
        page = panel.render_local_wolf_iskandar(p)
        self.assertEqual(page, panel.render_local_wolf_iskandar(p))
        for word in (
            "1,659",
            "96,000",
            "34.576%",
            "64.858%",
            "6.296%",
            "0.392–0.465",
            "不是硬件验收",
            panel.RESULT_SHA,
            "<svg",
            "未取得本地原始 PDF",
        ):
            self.assertIn(word, page)
        for forbidden in ("<script", "file://", "/workspace/", "/home/", "data:image"):
            self.assertNotIn(forbidden, page)

    def test_reject_scope_forgery(self):
        for key, value in (
            ("hardware_acceptance", True),
            ("measured_raw_rows", 1),
            ("full_dynamic_model_reproduced", True),
            ("source_transcription_sha256", "0" * 64),
        ):
            modified = copy.deepcopy(self.result)
            modified[key] = value
            with self.subTest(key=key), self.assertRaises(ValueError):
                panel._validate(modified)
        modified = copy.deepcopy(self.result)
        modified["synthetic_correlation"]["cases"][1]["relative_error"] = 0.0
        with self.assertRaises(ValueError):
            panel._validate(modified)

    def test_reject_wrong_catalog_or_digest(self):
        wrong = row()
        wrong["doi"] = "10.1109/icra.2018.8460614"
        with self.assertRaises(ValueError):
            panel.load_wolf_iskandar_projection("missing.json", panel.RESULT_SHA, wrong)
        with self.assertRaises(ValueError):
            panel.load_wolf_iskandar_projection("missing.json", "0" * 64, row())

    def test_exact_local_file_and_mutations(self):
        with tempfile.TemporaryDirectory() as root:
            path = Path(root).resolve() / "result.json"
            path.write_bytes(self.raw)
            p = panel.load_wolf_iskandar_projection(path, panel.RESULT_SHA, row())
            page = panel.render_local_wolf_iskandar(p)
            self.assertNotIn(str(path), page)
            path.write_bytes(self.raw + b" ")
            with self.assertRaises(ValueError):
                panel.load_wolf_iskandar_projection(path, panel.RESULT_SHA, row())
            path.write_bytes(self.raw)
            link = path.with_name("link.json")
            link.symlink_to(path)
            with self.assertRaises(ValueError):
                panel.load_wolf_iskandar_projection(link, panel.RESULT_SHA, row())

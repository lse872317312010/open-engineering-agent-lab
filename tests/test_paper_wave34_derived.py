"""Exact derived aggregate/metadata local panel tests; no original assets."""

import copy
import json
import os
import unittest
from pathlib import Path

from tools.workbench import paper_bassani_avc_evidence as b
from tools.workbench import paper_colgate_unilateral_evidence as c


def colgate_row():
    return dict(
        doi=c.DOI,
        input_policy="operator_local",
        intake_cohort="classic36",
        cohort_ref=dict(group="classic", id="8.7"),
        entrypoint=dict(
            path=c.ENTRY, module="benchmarks.classic_colgate_figure4", sha256=c.ENTRY_SHA
        ),
    )


def bassani_row():
    return dict(
        doi=b.DOI,
        input_policy="operator_local",
        intake_cohort="frontier_dec30",
        cohort_ref=None,
        entrypoint=dict(path=b.ENTRY, module="benchmarks.frontier_bassani_avc", sha256=b.CODE_SHA),
    )


class Wave34DerivedPanelTest(unittest.TestCase):
    def test_wrong_catalog_and_digest_fail_before_file_read(self):
        for mod, loader, row in (
            (c, c.load_colgate_unilateral_projection, colgate_row()),
            (b, b.load_bassani_avc_projection, bassani_row()),
        ):
            with self.subTest(doi=mod.DOI), self.assertRaisesRegex(ValueError, "digest"):
                loader("/does-not-exist", "0" * 64, row)
            with (
                self.subTest(doi=mod.DOI),
                self.assertRaisesRegex(ValueError, "identity|entrypoint"),
            ):
                loader("/does-not-exist", mod.REVIEWED_RESULT_SHA, row | {"doi": "wrong"})

    @unittest.skipUnless(os.getenv("OEAL_WAVE34_COLGATE_RESULT"), "reviewed local aggregate needed")
    def test_colgate_actual_panel_and_semantic_negatives(self):
        path = Path(os.environ["OEAL_WAVE34_COLGATE_RESULT"]).resolve()
        projection = c.load_colgate_unilateral_projection(
            path, c.REVIEWED_RESULT_SHA, colgate_row()
        )
        html = c.render_local_colgate_unilateral(projection)
        self.assertIn("<svg", html)
        self.assertIn("25,068", html)
        self.assertIn("无·提前停止", html)
        self.assertNotIn(str(path), html)
        r = json.loads(path.read_bytes())
        for key, value in (
            ("hardware_acceptance", True),
            ("source", "wrong"),
        ):
            with self.subTest(key=key), self.assertRaises(ValueError):
                c._validate(r | {key: value})
        for index, key, value in (
            (8, "tail_angle_pp_rad", 0.0),
            (5, "positive_torque", 0),
            (9, "max_port_energy_excess_after_physical_dissipation_j", 0.0),
        ):
            altered = copy.deepcopy(r)
            altered["cases"][index][key] = value
            with self.subTest(index=index, key=key), self.assertRaises(ValueError):
                c._validate(altered)

    @unittest.skipUnless(os.getenv("OEAL_WAVE34_BASSANI_RESULT"), "reviewed local aggregate needed")
    def test_bassani_actual_panel_and_semantic_negatives(self):
        path = Path(os.environ["OEAL_WAVE34_BASSANI_RESULT"]).resolve()
        projection = b.load_bassani_avc_projection(path, b.REVIEWED_RESULT_SHA, bassani_row())
        html = b.render_local_bassani_avc(projection)
        self.assertIn("<svg", html)
        self.assertIn("Vd", html)
        self.assertIn("原始", html)
        self.assertNotIn(str(path), html)
        r = json.loads(path.read_bytes())
        for key, value in (
            ("independent_hardware_acceptance", True),
            ("model_axis_intro", "q"),
        ):
            with self.subTest(key=key), self.assertRaises(ValueError):
                b._validate(r | {key: value})
        altered = copy.deepcopy(r)
        altered["workbook"]["raw_waveform_replayed"] = True
        with self.assertRaises(ValueError):
            b._validate(altered)
        altered = copy.deepcopy(r)
        altered["native"]["rows"][2]["mechanical_order"] = 72
        with self.assertRaises(ValueError):
            b._validate(altered)


if __name__ == "__main__":
    unittest.main()

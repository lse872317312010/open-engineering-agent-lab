"""Private aggregate projection of the real source-pinned H9 LUT audit."""

import json
import os
import shutil
import tempfile
import unittest
from pathlib import Path

from test_paper_lc_evidence import PanelParser, temporary_bytes

from benchmarks import frontier_yepes_lut as y
from tools.workbench.paper_yepes_evidence import (
    DOI,
    ENTRY,
    _json,
    load_yepes_projection,
    render_local_yepes,
)


def catalog_row():
    # Root owns actual canonical manifest integration; fields here are exact
    # current reviewed entrypoint identity consumed by this standalone API.
    return dict(
        doi=DOI,
        input_policy="operator_local",
        intake_cohort="frontier_dec30",
        entrypoint=dict(path=ENTRY, sha256=y.sha(Path(y.__file__).read_bytes())),
    )


class YepesEvidenceUnitTests(unittest.TestCase):
    def test_duplicate_result_key(self):
        with self.assertRaisesRegex(ValueError, "duplicate"):
            _json(b'{"grid":1,"grid":2}')


@unittest.skipUnless(
    os.getenv("OEAL_YEPES_EVIDENCE_RESULT") and os.getenv("OEAL_YEPES_EVIDENCE_SOURCE"),
    "real Yepes assets required",
)
class YepesEvidenceActualTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.tmp.cleanup)
        cls.root = Path(cls.tmp.name).resolve()
        cls.result = cls.root / "result.json"
        cls.result.write_bytes(Path(os.environ["OEAL_YEPES_EVIDENCE_RESULT"]).read_bytes())
        cls.source = cls.root / "source"
        shutil.copytree(os.environ["OEAL_YEPES_EVIDENCE_SOURCE"], cls.source)
        cls.sha = os.environ["OEAL_YEPES_EVIDENCE_SHA256"]
        cls.row = catalog_row()

    def load(self, sha=None):
        return load_yepes_projection(self.result, sha or self.sha, self.source, self.row)

    def test_actual_aggregate_constraint_scope_and_negative(self):
        p = self.load()
        grids = p["grids"]
        self.assertEqual([g["nodes"] for _, g in grids], [217313, 2156, 2156])
        coarse = grids[0][1]["exceeds_limit_plus_0p001"]
        self.assertEqual(coarse["first_phase_positive_A"], 0)
        self.assertEqual(coarse["all_phase_abs_A"], 89133)
        self.assertEqual(coarse["selected_opposite_positive_V"], 0)
        self.assertEqual(coarse["all_line_abs_V"], 136663)
        self.assertEqual(grids[2][1]["exceeds_limit_plus_0p001"]["all_line_abs_V"], 1202)
        self.assertEqual(
            p["interpolation"]["partial_envelope_midpoints_torque_error_gt_0p001"], 385
        )
        self.assertAlmostEqual(p["interpolation"]["worst_partial_midpoint"]["error_Nm"], 4.8499994)
        self.assertFalse(p["desc"]["states"])
        self.assertEqual(p["comp"]["compiler_probes"], 648)

    def test_private_panel_determinism_no_invented_trace(self):
        page = render_local_yepes(self.load())
        self.assertEqual(page, render_local_yepes(self.load()))
        self.assertEqual(page.count("<rect"), 15)
        self.assertEqual(page.count("<polyline"), 0)
        self.assertNotIn(str(self.source), page)
        self.assertIn("不绘制未记录", page)
        self.assertIn("全部15线对", page)
        self.assertIn("386", page)
        parser = PanelParser()
        parser.feed('<article id="yepes">' + page + "</article>")
        self.assertEqual(parser.panels, ["yepes"])
        self.assertFalse(parser.active)

    def test_wrong_result_source_and_entrypoint(self):
        with self.assertRaisesRegex(ValueError, "result identity"):
            self.load("0" * 64)
        row = catalog_row()
        row["entrypoint"]["sha256"] = "0" * 64
        with self.assertRaisesRegex(ValueError, "entrypoint bytes"):
            load_yepes_projection(self.result, self.sha, self.source, row)
        wrong = self.source / "Readme.txt"
        with (
            temporary_bytes(wrong, wrong.read_bytes() + b"\n"),
            self.assertRaisesRegex(ValueError, "source identity"),
        ):
            self.load()

    def _resealed(self, mutator, reason):
        report = json.loads(self.result.read_bytes())
        mutator(report)
        raw = (json.dumps(report, sort_keys=True, allow_nan=False) + "\n").encode()
        with temporary_bytes(self.result, raw), self.assertRaisesRegex(ValueError, reason):
            self.load(y.sha(raw))

    def test_resealed_wrong_scope_model_counts_and_interpolation(self):
        self._resealed(lambda r: r.update(original_pdf_sha256="0" * 64), "source/run/scope")
        self._resealed(
            lambda r: r["compiler_and_independent_reference"].update(compiler_spec_sha256="0" * 64),
            "compiler-description",
        )
        self._resealed(
            lambda r: r["source_50_angle_metrics"]["exceeds_limit_plus_0p001"].update(
                all_phase_abs_A=0
            ),
            "constraint count",
        )
        self._resealed(
            lambda r: r["dense_subset_720_angle_metrics"].update(nodes=217313), "aggregate grid"
        )
        self._resealed(
            lambda r: r.update(dense_subset_selection_sha256="0" * 64), "subset selection"
        )
        self._resealed(
            lambda r: r["partial_cell_interpolation"]["worst_partial_midpoint"].update(
                valid_corners=4
            ),
            "interpolation negative",
        )

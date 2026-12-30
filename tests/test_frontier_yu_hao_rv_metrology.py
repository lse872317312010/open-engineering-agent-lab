"""Review-conditioned static Yu/Hao metrology and private aggregate tests."""

import copy
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from benchmarks import frontier_yu_hao_rv_metrology as b
from tools.workbench import paper_yu_hao_rv_evidence as p


def row():
    return dict(
        doi=p.DOI, input_policy="bundled", source_status="indexed_exact_text_transcription",
        intake_cohort="frontier_dec30", cohort_ref=None,
        entrypoint=dict(path=p.ENTRY, module=p.MODULE, sha256=p.CODE_SHA),
    )


class ReviewedRVTest(unittest.TestCase):
    def test_scope_trace_and_reversible_negatives(self):
        r = b.run()
        self.assertEqual(r, b.run())
        self.assertEqual(b.sha(b.canonical(r)), p.RESULT_SHA)
        self.assertEqual(r["compiled_cases"], 4428)
        self.assertEqual(r["synthetic_trace_sha256"], b.TRACE_SHA)
        self.assertAlmostEqual(r["apparent_outer_reference_ratio"], 8.616666666666667)
        self.assertAlmostEqual(r["conditional_artifact_stiffness_Nm_per_arcsec"], 2.0363238512)
        self.assertLess(r["compiled_max_abs_error_arcsec"], 1e-10)
        self.assertFalse(r["hardware_acceptance"])
        self.assertFalse(r["original_scientific_acceptance"])
        self.assertFalse(r["closed_loop_admission"])
        self.assertEqual(len(r["intervals"]), 36)
        self.assertEqual(len(r["scenarios"]), 54)
        for i, j in zip(r["intervals"][::2], r["intervals"][1::2], strict=True):
            self.assertGreater(i["ls_angle_only_Nm_per_arcsec"][0],
                               j["ls_angle_only_Nm_per_arcsec"][1])
        self.assertEqual(p._validate(r), r)

    def test_typed_source_and_scope_negatives(self):
        with patch.object(b, "TEXT", b.TEXT + " altered"):
            with self.assertRaisesRegex(ValueError, "transcription"):
                b.model()
        with self.assertRaisesRegex(ValueError, "fixture"):
            b.fixture(b.F(1), "unreviewed")
        r = b.run()
        with self.assertRaises(ValueError):
            p._validate(r | {"original_scientific_acceptance": True})
        wrong = copy.deepcopy(r)
        wrong["scenarios"][0]["apparent_outer_Nm_per_arcsec"] = 1.8
        with self.assertRaises(ValueError):
            p._validate(wrong)
        wrong = copy.deepcopy(r)
        wrong["intervals"][0]["ls_angle_only_Nm_per_arcsec"] = [1.0, 2.0]
        with self.assertRaises(ValueError):
            p._validate(wrong)

    def test_panel_anchor_and_wrong_digest(self):
        with self.assertRaisesRegex(ValueError, "canonical"):
            p.load_yu_hao_rv_projection("/missing", p.RESULT_SHA, row() | {"doi": "wrong"})
        with self.assertRaisesRegex(ValueError, "digest"):
            p.load_yu_hao_rv_projection("/missing", "0" * 64, row())

    def test_fresh_publication_and_verify(self):
        with tempfile.TemporaryDirectory() as d:
            out = Path(d) / "aggregate.json"
            b.publish(out)
            self.assertEqual(b.sha(out.read_bytes()), p.RESULT_SHA)
            b.publish(out, verify_only=True)
            with self.assertRaisesRegex(ValueError, "fresh"):
                b.publish(out)
            actual = p.load_yu_hao_rv_projection(out, p.RESULT_SHA, row())
            h = p.render_local_yu_hao_rv(actual)
            self.assertEqual(h, p.render_local_yu_hao_rv(actual))
            self.assertIn("<svg", h)
            self.assertIn("4,428", h)
            self.assertIn("15.51", h)
            self.assertNotIn(str(out), h)
            with out.open("ab") as f:
                f.write(b"\n")
            with self.assertRaisesRegex(ValueError, "differ"):
                b.publish(out, verify_only=True)
            with self.assertRaisesRegex(ValueError, "bytes differ"):
                p.load_yu_hao_rv_projection(out, p.RESULT_SHA, row())

    @unittest.skipUnless(os.getenv("OEAL_YU_HAO_RV_RESULT"), "reviewed local aggregate absent")
    def test_actual_local_panel(self):
        path = Path(os.environ["OEAL_YU_HAO_RV_RESULT"]).resolve()
        result = p.load_yu_hao_rv_projection(path, p.RESULT_SHA, row())
        self.assertEqual(result["report"], json.loads(path.read_bytes()))
        html = p.render_local_yu_hao_rv(result)
        self.assertNotIn(str(path), html)
        self.assertNotIn("<script", html)
        self.assertIn("角秒", html)


if __name__ == "__main__":
    unittest.main()

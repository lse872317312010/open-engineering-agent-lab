"""Wen bounded electrical/identification regressions, not scientific acceptance."""
import contextlib
import io
import json
import unittest
from unittest.mock import patch

import numpy as np

from benchmarks import frontier_wen_rls as wen


class WenRLS(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.result, cls.trace = wen.replay()

    def test_scope_and_counts(self):
        r = self.result
        self.assertEqual(r["native_holds"], 3600)
        self.assertEqual(r["native_rk4_substeps"], 14400)
        self.assertEqual(r["offline_estimator_cases"], 54)
        self.assertEqual(len(self.trace.splitlines()), 3601)
        self.assertEqual(r["source_kind"], "transcription")
        self.assertEqual(r["scientific_validation"], "not_independently_validated")
        for flag in ("native_closed_loop", "original_paper_numerical_reproduction",
                     "hardware_acceptance"):
            self.assertEqual(r[flag], "not_evaluated")
        self.assertLess(r["max_native_exact_error_A"], 1e-9)
        self.assertLess(r["max_eq11_identity_error_A"], 1e-10)
        self.assertLess(r["max_compiled_error_A"], 1e-10)

    def test_rank_and_epoch_mismatch_are_not_admissions(self):
        for case in self.result["conditions"]:
            est = case["estimators"]
            self.assertEqual(len(est), 9)
            oracle = est["oracle_equiv"]
            if case["condition"] == "id0":
                self.assertEqual(oracle["rank"], 1)
                self.assertFalse(oracle["numerical_full_rank_only"])
                self.assertGreater(abs(oracle["theta_H"][0]-wen.DELTA[0]), .01)
            else:
                self.assertEqual(oracle["rank"], 2)
                np.testing.assert_allclose(oracle["theta_H"], wen.DELTA,
                                           rtol=0, atol=1e-7)
            if case["condition"] == "steady_mtp" and case["rpm"] == 600:
                self.assertGreater(est["start_epoch"]["true_residual_max_A"], 1e-4)
                self.assertGreater(est["R_half"]["true_residual_max_A"], 1e-4)
                self.assertGreater(est["flux_half"]["true_residual_max_A"], 1e-3)
                self.assertGreater(est["literal_eq18_PI"]["clips"], 0)

    def test_mtpa_printed_radical_and_corrected_candidate(self):
        rows = self.result["mtpa_literal_and_candidate"]
        for row in rows:
            if row["current_A"] >= 5:
                self.assertLess(row["literal_radicand"], 0)
            self.assertGreater(row["corrected_radicand"], 0)
        self.assertAlmostEqual(rows[3]["corrected_id_A"], -1.8349112, places=6)

    def test_independent_exponential_simple_exact_cases(self):
        diag = np.diag([-0.1, 0.03, 0.])
        np.testing.assert_allclose(wen._exp(diag), np.diag(np.exp(np.diag(diag))),
                                   atol=1e-15, rtol=0)
        nilpotent = np.array([[0., 2.], [0., 0.]])
        np.testing.assert_allclose(wen._exp(nilpotent), np.eye(2)+nilpotent,
                                   atol=1e-15, rtol=0)

    def test_cli_emits_strict_json_and_rejects_unknown_inputs(self):
        with patch.object(wen, "replay", return_value=(self.result, self.trace)):
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                self.assertEqual(wen.main([]), 0)
            self.assertEqual(json.loads(out.getvalue()), self.result)
            with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
                wen.main(["--resistance", ".2"])


if __name__ == "__main__":
    unittest.main()

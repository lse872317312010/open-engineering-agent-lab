import importlib.util
import json
import os
import shutil
import tempfile
import unittest
from pathlib import Path

import numpy as np

from benchmarks import oltem_source_profile_fingerprint as o

PDF = os.environ.get("OEAL_OLTEM_SOURCE_PDF")
DATA = os.environ.get("OEAL_OLTEM_SOURCE_DATASET")
BASELINE = os.environ.get("OEAL_OLTEM_PRIOR_BASELINE")


class OltemFingerprintTests(unittest.TestCase):
    def test_independent_discovery_and_corroboration(self):
        dst = [(np.array([0., 1.]), np.array([1., 2.])) for _ in range(4)]
        profiles = {3: np.array([[1., 6., 6., 6.], [2., 7., 7., 7.]]),
                    4: np.array([[8., 1., 1., 1.], [9., 2., 2., 2.]])}
        rows = o.rank_profiles(dst, profiles)
        self.assertEqual(min(rows, key=lambda r: r["pm_discovery_score"])["profile"], 3)
        self.assertEqual(min(rows, key=lambda r: r["stator_corroboration_score"])["profile"], 4)
        self.assertTrue(o.reported_metric_audit()["table3_oltem_lower_mse_all_nodes_vs_all"])
        self.assertTrue(o.reported_metric_audit()["table3_maximum_other_model_better"]["OLTEM-SC-SE"])

    def test_reject_wrong_source_and_bad_projection(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d)/"file"
            p.write_bytes(b"wrong source")
            with self.assertRaisesRegex(ValueError, "identity"):
                o.source_image(p)
            with self.assertRaisesRegex(ValueError, "identity"):
                o.baseline_context(p, [60, 62, 74])
        with self.assertRaisesRegex(ValueError, "outside"):
            o.project(np.array([[0, 250.]]), 0, 0, 0, 0)

    @unittest.skipUnless(PDF and DATA and BASELINE and importlib.util.find_spec("PIL")
                         and shutil.which("pdfimages"), "exact source/measurement optional")
    def test_actual_measured_fingerprints(self):
        with tempfile.TemporaryDirectory() as d:
            out = Path(d)/"result"
            o.run(Path(PDF), Path(DATA), Path(BASELINE), out)
            r = json.loads((out/"result.json").read_text())
            self.assertEqual(r["candidate_profiles"], [60, 62, 74])
            self.assertTrue(r["candidate_matching_unique_under_guards"])
            self.assertEqual(r["candidate_profile_rows"], 63904)
            self.assertFalse(r["author_profile_ids_explicit"])
            self.assertFalse(r["author_train_validation_split_known"])
            self.assertFalse(r["original_numerical_reproduction"])
            for s, pid in zip(r["source_fingerprint_segments"], [60, 62, 74], strict=True):
                self.assertEqual(s["pm_winner_ids"], [pid])
                self.assertEqual(s["stator_winner_ids"], [pid])
                self.assertGreater(s["pm_min_runner_margin_C"], 4)
                self.assertGreater(s["stator_min_runner_margin_C"], 7)
                self.assertEqual(len(s["variants"]), 27)
                self.assertEqual(len(s["nominal_all_69_candidate_scores"]), 69)
            self.assertEqual(r["prior_measured_baseline_context"]["prior_test_transitions"], 63901)
            with self.assertRaisesRegex(ValueError, "fresh output"):
                o.run(Path(PDF), Path(DATA), Path(BASELINE), out)


if __name__ == "__main__":
    unittest.main()

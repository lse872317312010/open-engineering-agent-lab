import importlib.util
import os
import tempfile
import unittest
from pathlib import Path

from benchmarks import lizarraga_validation_labels as m

SOURCE = os.getenv("OEAL_LIZARRAGA_VALIDATION_SOURCE")


class LizarragaValidationLabelsTest(unittest.TestCase):
    def test_display_rounding_and_guards(self):
        r = {"a": "10.12", "b": "0.001", "v": "10.12"}
        self.assertTrue(m.rounded_compatible(r, ("a", "b"), (m.D(1), m.D(1)), "v")[1])
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "fresh.json"
            with self.assertRaises(ValueError):
                m.main([tmp, "--output", str(p)])
            self.assertFalse(p.exists())

    @unittest.skipUnless(SOURCE, "exact reviewed data")
    def test_actual_summary(self):
        blob = m.pinned(SOURCE)
        r, row = m.summary(blob[m.CSV])
        self.assertEqual(r["rows"], 201)
        self.assertEqual(r["objective_display_compatible"], 201)
        self.assertEqual(r["total_display_compatible"], 201)
        self.assertEqual(r["negative_amplitude_labels"], {"divergence": 102})
        self.assertEqual(r["positive_amplitude_labels"], {"divergence": 6, "no_settling": 93})
        self.assertEqual(r["penalty_ge_jfail"], 201)
        self.assertEqual(r["infinite_reported_settling"], 201)
        self.assertEqual(row["eval"], "91")
        self.assertEqual(row["rep"], "1")
        self.assertEqual(row["A"], "-100")

    @unittest.skipUnless(SOURCE and importlib.util.find_spec("scipy"), "exact MAT and scipy")
    def test_actual_pair_and_atomic(self):
        r = m.run(SOURCE)
        self.assertFalse(r["source_signed_configuration_confirmed"])
        self.assertFalse(r["published_figure_identity_confirmed"])
        self.assertFalse(r["predeclared_early_session"]["exact_csv_eval91_metric_binding"])
        x = r["predeclared_late_session"]
        self.assertTrue(x["exact_csv_eval91_metric_binding"])
        self.assertTrue(x["signed_hypothesis_penalty_matches_csv_eval91"])
        self.assertTrue(x["signed_hypothesis_total_matches_csv_eval91"])
        self.assertFalse(x["absolute_bound_divergence"])
        self.assertIsNone(x["source_suffix_settling_s"])
        self.assertLess(x["scalar_reference_max_defect"], 1e-9)
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "result.json"
            m.main([SOURCE, "--output", str(path)])
            before = path.read_bytes()
            m.main([SOURCE, "--output", str(path), "--verify-only"])
            self.assertEqual(path.read_bytes(), before)
            with self.assertRaises(ValueError):
                m.main([SOURCE, "--output", str(path)])

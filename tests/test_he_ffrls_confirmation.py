import copy
import tempfile
import unittest
from pathlib import Path

from benchmarks.confirm_he_ffrls import publish, reviewed
from oeal.he_ffrls_confirmation import _fixture, _oracle, confirm
from oeal.paper_pipeline import generate_algorithm


class HeConfirmationTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.model, cls.source, cls.sequence, cls.meta = reviewed()

    def test_actual_native_rows(self):
        report, witnesses, columns, rows = confirm(self.model, self.source, self.sequence)
        checks = report["checks"]
        self.assertEqual(len(rows), 96)
        self.assertEqual(len(witnesses), 20)
        self.assertEqual(checks["covered_equations"], 80)
        self.assertEqual(checks["accepted_ticks"], 84)
        self.assertEqual(checks["skipped_ticks"], 12)
        self.assertLess(checks["arbitrary_max_scaled_error"], 1e-11)
        self.assertLess(checks["normalized_state_max_error"], 1e-6)
        self.assertGreater(checks["normalized_covariance_min_eigenvalue"], 0)
        self.assertGreater(checks["wrong_per_row_forgetting_covariance_norm"], 1.0)
        self.assertGreater(checks["arbitrary_wrong_prior_gain_normalized_max"], 1.0)
        self.assertFalse(report["scope"]["physical_regression_confirmed"])
        self.assertEqual(report["scientific_acceptance"], "not_evaluated")

    def test_model_and_source_mutations(self):
        spec = copy.deepcopy(self.model["specification"])
        spec["equations"][0]["expr"] = "p00"
        with self.assertRaises(ValueError):
            confirm(generate_algorithm(spec, self.source), self.source, self.sequence)
        source = copy.deepcopy(self.source)
        source["citation"] = "wrong"
        with self.assertRaises(ValueError):
            confirm(self.model, source, self.sequence)

    def test_zero_regressors_with_same_acceptance_schedule_rejected(self):
        altered = copy.deepcopy(self.sequence)
        for sample in altered["inputs"]:
            for name in sample:
                if not name.endswith("lam"):
                    sample[name] = 0.0
        with self.assertRaisesRegex(ValueError, "exact reviewed He native input"):
            confirm(self.model, self.source, altered)

    def test_changed_native_value_same_schedule_rejected(self):
        altered = copy.deepcopy(self.sequence)
        row = next(s for s in altered["inputs"] if s["r0lam"] == 0.995)
        row["r0y"] += 0.0001
        with self.assertRaisesRegex(ValueError, "exact reviewed He native input"):
            confirm(self.model, self.source, altered)

    def test_wrong_forgetting_and_skip(self):
        for changed in ("r1lam", "r0lam"):
            seq = copy.deepcopy(self.sequence)
            row = next(s for s in seq["inputs"] if s["r0lam"] == 0.995)
            row[changed] = 0.5
            with self.assertRaises(ValueError):
                confirm(self.model, self.source, seq)
        seq = copy.deepcopy(self.sequence)
        row = next(s for s in seq["inputs"] if s["r0lam"] == 1.0)
        row["r1y"] = 1.0
        with self.assertRaises(ValueError):
            confirm(self.model, self.source, seq)
        sample, old = _fixture(1)
        old["p00"] = -1
        with self.assertRaises(ValueError):
            _oracle(sample, old)

    def test_missing_source_no_output(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp)
            (p / "source.pdf").write_bytes(b"%PDF-wrong")
            with self.assertRaises(ValueError):
                publish(p / "source.pdf", p / "out")
            self.assertFalse((p / "out").exists())

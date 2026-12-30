import copy
import tempfile
import unittest
from pathlib import Path

from benchmarks.confirm_lugre import publish, reviewed
from oeal.lugre_confirmation import confirm
from oeal.paper_pipeline import generate_algorithm


class LuGreConfirmationTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.model, cls.source, cls.sequence = reviewed()

    def test_coherent_held_recurrence(self):
        report, witnesses, _, rows = confirm(self.model, self.source, self.sequence)
        c = report["checks"]
        self.assertEqual(len(witnesses), 100)
        self.assertEqual(len(rows), 240)
        self.assertEqual(c["zero_velocity_frozen_ticks"], 24)
        self.assertLess(c["sequential_max_error_by_signal"]["force_n"], 1e-11)
        self.assertLessEqual(c["max_abs_normalized_z"], 1.0)
        self.assertGreater(c["wrong_new_state_force_max_N"], 100.0)
        self.assertIn("v-to-z only", report["scope"]["property2"])
        self.assertFalse(report["scope"]["continuous_velocity_equivalence_confirmed"])

    def test_tolerance_level_input_byte_mutation_rejected(self):
        seq = copy.deepcopy(self.sequence)
        seq["inputs"][7]["gain"] *= 1.00000000000001
        with self.assertRaisesRegex(ValueError, "exact reviewed LuGre publication input"):
            confirm(self.model, self.source, seq)

    def test_incoherent_host_features(self):
        for key in ("gain", "target", "lambda_rate", "drive_rate", "vn"):
            seq = copy.deepcopy(self.sequence)
            seq["inputs"][7][key] += 0.01
            with self.assertRaises(ValueError):
                confirm(self.model, self.source, seq)

    def test_altered_clock_and_source(self):
        spec = copy.deepcopy(self.model["specification"])
        spec["period_s"] *= 2
        with self.assertRaises(ValueError):
            confirm(generate_algorithm(spec, self.source), self.source, self.sequence)
        source = copy.deepcopy(self.source)
        source["citation"] = "wrong"
        with self.assertRaises(ValueError):
            confirm(self.model, source, self.sequence)

    def test_bad_pdf_before_native_work(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "source.pdf").write_bytes(b"%PDF-wrong")
            with self.assertRaises(ValueError):
                publish(root / "source.pdf", root / "out")
            self.assertFalse((root / "out").exists())

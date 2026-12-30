import copy
import tempfile
import unittest
from pathlib import Path

from benchmarks.confirm_wang_rst import publish, reviewed
from oeal.paper_pipeline import generate_algorithm
from oeal.wang_rst_confirmation import confirm


class WangRSTConfirmationTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.model, cls.source, cls.sequence, cls.native, cls.negative = reviewed()

    def test_actual_native_recurrence(self):
        report, witnesses, _, rows = confirm(self.model, self.source, self.sequence)
        checks = report["checks"]
        self.assertEqual(len(witnesses), 41)
        self.assertEqual(len(rows), 300)
        self.assertEqual(checks["covered_equations"], 12)
        self.assertLess(checks["sequential_max_error"], 1e-7)
        self.assertGreater(checks["wrong_cascade_state_voltage_max_V"], 1)
        self.assertGreater(checks["disturbance_numerator_at_cancelled_root_abs"], 1e-8)
        self.assertEqual(report["scientific_acceptance"], "not_evaluated")
        self.assertGreater(self.native["ocr_negative_error_a"], 1.0)
        self.assertEqual(self.negative["status"], "blocked_equilibrium_voltage")

    def test_changed_final_native_sample_rejected(self):
        seq = copy.deepcopy(self.sequence)
        seq["inputs"][-1]["rd"] = 1000.0
        with self.assertRaisesRegex(ValueError, "exact reviewed Wang native input"):
            confirm(self.model, self.source, seq)

    def test_mutated_clock_equations_and_source(self):
        for mutation in ("clock", "polarity", "cascade"):
            spec = copy.deepcopy(self.model["specification"])
            if mutation == "clock":
                spec["period_s"] *= 2
            elif mutation == "polarity":
                eq = next(e for e in spec["equations"] if e["name"] == "cmdd")
                eq["expr"] = eq["expr"].replace("T0q*rq", "T0q*rd")
            else:
                next(e for e in spec["equations"] if e["name"] == "copyu3d")["expr"] = "cmdd"
            with self.assertRaises(ValueError):
                confirm(generate_algorithm(spec, self.source), self.source, self.sequence)
        source = copy.deepcopy(self.source)
        source["citation"] = "wrong"
        with self.assertRaises(ValueError):
            confirm(self.model, source, self.sequence)

    def test_bad_pdf_never_creates_output(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "source.pdf").write_bytes(b"%PDF-wrong")
            with self.assertRaises(ValueError):
                publish(root / "source.pdf", root / "out")
            self.assertFalse((root / "out").exists())

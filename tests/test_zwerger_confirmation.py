import copy
import csv
import importlib.util
import os
import tempfile
import unittest
from pathlib import Path

from benchmarks.confirm_zwerger_body import NATIVE_INPUTS, publish, reviewed
from oeal.ir import document_hash
from oeal.paper_pipeline import generate_algorithm
from oeal.paper_source import ingest_source, read_json
from oeal.zwerger_confirmation import _fixture, _positive_inductances, _rational_reference, confirm

HAS_SCIPY = importlib.util.find_spec("scipy") is not None
FIXTURE = os.environ.get("OEAL_CONFIRMATION_ZWERGER")


class ZwergerConfirmationTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if HAS_SCIPY:
            cls.model, cls.source, cls.sequence, cls.info, cls.negative = reviewed()
        elif FIXTURE:
            root = Path(FIXTURE)
            cls.model = read_json(root / "model.json")
            cls.source = ingest_source(
                Path(__file__).resolve().parents[1] / "examples/paper/cd_zwerger.md",
                citation="Zwerger 10.1016/j.isatra.2024.12.037, Eqs17–18,33–46,60–69, Listing 1",
                source_kind="transcription",
            )
            with (root / "trace.csv").open() as f:
                cls.sequence = {
                    "inputs": [
                        {n[6:]: float(v) for n, v in row.items() if n.startswith("input.")}
                        for row in csv.DictReader(f)
                    ]
                }
            if document_hash(cls.sequence) != NATIVE_INPUTS:
                raise ValueError("actual fixture input identity differs")
            cls.info = cls.negative = None
        else:
            raise unittest.SkipTest("SciPy or exact operator replay fixture unavailable")

    def test_actual_native_and_negative(self):
        report, witnesses, _, rows = confirm(self.model, self.source, self.sequence)
        checks = report["checks"]
        self.assertEqual(len(witnesses), 24)
        self.assertEqual(len(rows), 200)
        self.assertEqual(checks["covered_equations"], 19)
        self.assertLess(checks["arbitrary_relative_max_error"], 1e-12)
        self.assertGreater(checks["listing_same_old_state_prior_L_difference_H"], 1e-8)
        self.assertGreater(checks["min_covariance_eigenvalue"], 0.0)
        if HAS_SCIPY:
            self.assertEqual(self.negative["status"], "estimate_stop")
            self.assertEqual(self.negative["steps"], 18)
        self.assertFalse(report["scope"]["author_identification_confirmed"])
        self.assertEqual(report["scientific_acceptance"], "not_evaluated")

    def test_changed_final_negative_L_attack_rejected(self):
        seq = copy.deepcopy(self.sequence)
        seq["inputs"][-1]["meas"] = -250.0
        with self.assertRaisesRegex(ValueError, "exact reviewed Zwerger native input"):
            confirm(self.model, self.source, seq)
        for values in (
            (0.001, 0.001, -0.001),
            (0.001, float("nan"), 0.001),
            (-0.001, 0.001, 0.001),
        ):
            with self.assertRaisesRegex(ValueError, "nonpositive"):
                _positive_inductances(*values)

    def test_mutations_and_bad_covariance(self):
        spec = copy.deepcopy(self.model["specification"])
        next(e for e in spec["equations"] if e["name"] == "Lp")["expr"] = "L+T*g*ip*num"
        with self.assertRaises(ValueError):
            confirm(generate_algorithm(spec, self.source), self.source, self.sequence)
        source = copy.deepcopy(self.source)
        source["citation"] = "wrong"
        with self.assertRaises(ValueError):
            confirm(self.model, source, self.sequence)
        sample, state = _fixture(1)
        state["s"] = 1.0
        with self.assertRaises(ValueError):
            _rational_reference(sample, state, self.model["specification"]["parameters"])
        state["L"] = 0
        with self.assertRaises(ValueError):
            _rational_reference(sample, state, self.model["specification"]["parameters"])


class ZwergerSourceGuardTest(unittest.TestCase):
    def test_missing_pdf_no_output(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "source.pdf").write_bytes(b"%PDF-wrong")
            with self.assertRaises(ValueError):
                publish(root / "source.pdf", root / "out")
            self.assertFalse((root / "out").exists())

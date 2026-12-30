import copy
import importlib.util
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from benchmarks.confirm_zwerger_body import (
    FIXTURE,
    NATIVE_INPUTS,
    publish,
    reviewed,
    verify_native_regression,
)
from oeal.ir import document_hash
from oeal.paper_pipeline import generate_algorithm
from oeal.zwerger_confirmation import _fixture, _positive_inductances, _rational_reference, confirm

HAS_SCIPY = importlib.util.find_spec("scipy") is not None


class ZwergerConfirmationTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.model, cls.source, cls.sequence, cls.info, cls.negative = reviewed()
        if document_hash(cls.sequence) != NATIVE_INPUTS:
            raise ValueError("actual fixture input identity differs")

    def test_actual_native_and_negative(self):
        report, witnesses, _, rows = confirm(self.model, self.source, self.sequence)
        checks = report["checks"]
        self.assertEqual(len(witnesses), 24)
        self.assertEqual(len(rows), 200)
        self.assertEqual(checks["covered_equations"], 19)
        self.assertLess(checks["arbitrary_relative_max_error"], 1e-12)
        self.assertGreater(checks["listing_same_old_state_prior_L_difference_H"], 1e-8)
        self.assertGreater(checks["min_covariance_eigenvalue"], 0.0)
        self.assertEqual(self.negative["status"], "estimate_stop")
        self.assertEqual(self.negative["steps"], 18)
        self.assertFalse(report["scope"]["author_identification_confirmed"])
        self.assertEqual(report["scientific_acceptance"], "not_evaluated")

    @unittest.skipUnless(HAS_SCIPY, "optional native regression requires SciPy")
    def test_fresh_native_regression_with_platform_rounding(self):
        from benchmarks import cd_zwerger as z

        args = self.model, self.source, self.sequence, self.info, self.negative
        self.assertLessEqual(verify_native_regression(*args), 2e-7)
        original = z.simulate(
            self.source, "body", family="full", ticks=200, speed=150.0, tuned=True, high=True
        )
        negative = z.simulate(self.source, "body", family="full", ticks=200)
        # Simulate platform-level drift in native samples *without* admitting it to
        # the exact fixed confirmation. Fresh behavioral checks are a separate scope.
        fresh = copy.deepcopy(original)
        fresh[1][0][-1]["meas"] += 1e-10
        with patch.object(z, "simulate", side_effect=[fresh, negative]):
            self.assertLessEqual(verify_native_regression(*args), 2e-7)
        with self.assertRaisesRegex(ValueError, "exact reviewed Zwerger native input"):
            confirm(self.model, self.source, {"inputs": fresh[1][0]})
        fresh[1][0][-1]["meas"] += 0.01
        with patch.object(z, "simulate", return_value=fresh):
            with self.assertRaisesRegex(ValueError, "fresh trajectory exceeds"):
                verify_native_regression(*args)

    def test_fixture_single_byte_tamper(self):
        raw = bytearray(FIXTURE.read_bytes())
        raw[len(raw) // 2] ^= 1
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "fixture.json"
            path.write_bytes(raw)
            with self.assertRaisesRegex(ValueError, "fixture bytes differ"):
                reviewed(path)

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

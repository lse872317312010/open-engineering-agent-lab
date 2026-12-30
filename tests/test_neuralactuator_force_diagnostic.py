"""Offline guard/provenance; optional exact user-authorized local source replay."""

import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

import numpy as np

from benchmarks import neuralactuator_force_diagnostic as b


class TestNeuralActuatorForceDiagnostic(unittest.TestCase):
    def test_guard_prevents_compiler_call(self):
        model = Mock()
        lower, upper = np.zeros(8), np.ones(8)
        tests = [
            np.full(8, -1.0),
            np.full(8, 2.0),
            np.full(8, np.nan),
            np.full(8, np.inf),
            np.zeros(7),
            np.zeros((8, 1)),
        ]
        for row in tests:
            with self.assertRaisesRegex(ValueError, "Outside marginal"):
                b.guarded_force(model, row, lower, upper)
        model.step.assert_not_called()
        model.step.return_value = {"outputs": {"force_x_over_one_n": 0.5}}
        self.assertEqual(b.guarded_force(model, np.ones(8), lower, upper), 0.5)

    def test_missing_tampered_source_no_output(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            with self.assertRaisesRegex(ValueError, "Missing or linked"):
                b.run(root, root / "out")
            p = root / b.SCHEMA
            p.parent.mkdir()
            p.write_bytes(b"x" * b.SOURCES[b.SCHEMA][0])
            with self.assertRaisesRegex(ValueError, "identity mismatch"):
                b.run(root, root / "out")
            self.assertFalse((root / "out").exists())

    def test_both_hashes_required(self):
        raw = b"test"
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            p = root / b.SCHEMA
            p.parent.mkdir()
            p.write_bytes(raw)
            with patch.object(b, "SOURCES", {b.SCHEMA: (len(raw), b.sha(raw), "0" * 40)}):
                with self.assertRaisesRegex(ValueError, "identity mismatch"):
                    b.read_sources(root)

    def test_empty_scoring_never_returns_zero_error(self):
        self.assertIsNone(b.metrics(np.array([]), np.array([])))

    def test_atomic_publish_and_verify_only(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            out = root / "out"
            with patch.object(b, "render", side_effect=RuntimeError("failure")):
                with self.assertRaisesRegex(RuntimeError, "failure"):
                    b.run(root, out)
            self.assertFalse(out.exists())
            files = {"result.json": b"{}", "trace.csv": b"one", "receipt.json": b"{}"}
            with patch.object(b, "render", return_value=files):
                b.run(root, out)
                b.run(root, out, verify_only=True)
                with self.assertRaisesRegex(ValueError, "already exists"):
                    b.run(root, out)
                (out / "trace.csv").write_bytes(b"tamper")
                with self.assertRaisesRegex(ValueError, "replay mismatch"):
                    b.run(root, out, verify_only=True)

    @unittest.skipUnless(os.environ.get("OEAL_NEURALACTUATOR_SOURCE_ROOT"), "author source absent")
    def test_exact_source_replay_reproducible_and_tamper(self):
        root = Path(os.environ["OEAL_NEURALACTUATOR_SOURCE_ROOT"])
        with tempfile.TemporaryDirectory() as temp:
            out = Path(temp)
            first = b.run(root, out / "one")
            second = b.run(root, out / "two")
            self.assertEqual(first, second)
            for filename in ("result.json", "trace.csv", "receipt.json"):
                self.assertEqual(
                    (out / "one" / filename).read_bytes(), (out / "two" / filename).read_bytes()
                )
            self.assertEqual(b.run(root, out / "one", verify_only=True), first)
            self.assertEqual(first["train_count"], 866)
            self.assertEqual(first["train_rank"], 9)
            self.assertEqual(first["record_count"], 1950)
            self.assertEqual(first["compiled_scalar_count"], 1840)
            test = first["records"][b.TEST]
            self.assertEqual(test["guard_rejected"], 105)
            self.assertAlmostEqual(test["inside"]["mae_N"], 0.5014950039471954, places=9)
            ref = first["records"][b.REFERENCE]
            self.assertEqual(ref["label_valid"], 0)
            self.assertIsNone(ref["inside"])
            self.assertIsNone(ref["all_offline"])
            for name in (
                "author_transformer_reproduced",
                "physical_actuator_torque_verified",
                "native_closed_loop_verified",
                "scientific_acceptance",
                "independent_hardware_verified",
            ):
                self.assertFalse(first[name])
            tamper = out / "tamper"
            for name in b.SOURCES:
                p = tamper / name
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_bytes((root / name).read_bytes())
            target = tamper / b.TEST
            raw = target.read_bytes()
            target.write_bytes(bytes([raw[0] ^ 1]) + raw[1:])
            with self.assertRaisesRegex(ValueError, "identity mismatch"):
                b.run(tamper, out / "bad")
            self.assertFalse((out / "bad").exists())

"""Bauer source-identity, parser and publication guard tests."""

import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np

from benchmarks import bauer_lubricant_observer as b


class TestBauerThermalHoldout(unittest.TestCase):
    def test_exact_hash_and_missing_source_required(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            source = root / "source.csv"
            out = root / "result"
            with self.assertRaisesRegex(ValueError, "Missing or linked"):
                b.run(source, out)
            source.write_bytes(b"x" * b.SOURCE_BYTES)
            with self.assertRaisesRegex(ValueError, "identity mismatch"):
                b.run(source, out)
            self.assertFalse(out.exists())

    def test_dimensions_cadence_and_finite(self):
        prefix = b"t,T_L,T_H,T_E,theta_dot,tau_f\n"
        good = prefix + b"0,20,20,20,1,2\n.025,20,20,20,-1,-2\n"
        data = b.parse_csv(good, 2)
        signed, physical = b.heat_power(data)
        np.testing.assert_array_equal(signed, [2, 2])
        np.testing.assert_array_equal(physical, [2, 2])
        for raw, error in (
            (good.replace(b"T_L", b"bad"), "header mismatch"),
            (good.replace(b"-1,-2", b"-1"), "dimensions mismatch"),
            (good.replace(b".025", b".026"), "cadence mismatch"),
            (good.replace(b"20,20,20", b"NaN,20,20"), "Nonfinite"),
        ):
            with self.subTest(error=error), self.assertRaisesRegex(ValueError, error):
                b.parse_csv(raw, 2)
        data[1, 5] = 2
        with self.assertRaisesRegex(ValueError, "sign convention"):
            b.heat_power(data)

    def test_native_identity_and_failed_render_no_output(self):
        b.verify_native()
        with tempfile.TemporaryDirectory() as temp:
            out = Path(temp) / "result"
            with (
                patch.object(b, "load_source"),
                patch.object(b, "replay", side_effect=RuntimeError("injected failure")),
            ):
                with self.assertRaisesRegex(RuntimeError, "injected"):
                    b.run("unused", out)
            self.assertFalse(out.exists())

    def test_publish_verify_and_tamper_rejection(self):
        with tempfile.TemporaryDirectory() as temp:
            out = Path(temp) / "result"
            with (
                patch.object(b, "load_source"),
                patch.object(b, "replay", return_value=({"value": 1}, b"trace\n")),
            ):
                b.run("unused", out)
                b.run("unused", out, True)
                with self.assertRaisesRegex(ValueError, "fresh"):
                    b.run("unused", out)
                (out / "trace.csv").write_bytes(b"changed")
                with self.assertRaisesRegex(ValueError, "Replay output differs"):
                    b.run("unused", out, True)

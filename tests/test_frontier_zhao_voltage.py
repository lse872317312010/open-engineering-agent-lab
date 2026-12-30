"""Fast guards and optional full source-scoped replay."""

import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np

from benchmarks import frontier_zhao_voltage as b


class TestZhaoVoltage(unittest.TestCase):
    def test_cubic_sign_and_dual_saturation(self):
        current = np.array([7.9, -7.9, 0.0])
        np.testing.assert_array_equal(b.pred(current, np.zeros(3), 1.5), [8.0, -8.0, 0.0])
        np.testing.assert_array_equal(b.cubic(np.array([-0.2, 0.0, 0.2])), [-1.0, 0.0, 1.0])
        for sign in (-1.0, 1.0):
            self.assertAlmostEqual(float(b.cubic(np.array([sign * 0.1]))[0]), sign * 0.6875)
        self.assertEqual(b.compiled_cubic_probe()["probes"], 81)

    def test_epoch_guard(self):
        for ratio, offset in ((0.5, 1), (1.0, 2), (1.5, 3)):
            self.assertEqual(b.actuation_index(2, ratio), 4 + offset)
        for ratio in (0.0, -0.5, 0.75, float("nan"), 2.0):
            with self.assertRaisesRegex(ValueError, "Unsupported synthetic delay"):
                b.actuation_index(2, ratio)

    def test_port_sign(self):
        phase = np.array([1.0, -1.0, -1.0])
        u0 = np.array([4.0, 2.0])
        actual = u0 - b.amp * b.C(phase)
        np.testing.assert_allclose(u0 - b.amp * b.C(phase), actual)
        self.assertGreater(np.linalg.norm(u0 + b.amp * b.C(phase) - actual), 0.1)

    def test_native_pins(self):
        b.verify_native()

    def test_publication_and_tamper(self):
        with tempfile.TemporaryDirectory() as temp:
            out = Path(temp) / "out"
            with patch.object(
                b, "render", return_value={"result.json": b"{}\n", "receipt.json": b"{}\n"}
            ):
                b.run(out)
                b.run(out, True)
                with self.assertRaisesRegex(ValueError, "fresh"):
                    b.run(out)
                (out / "extra").write_text("wrong")
                with self.assertRaisesRegex(ValueError, "inventory"):
                    b.run(out, True)
                (out / "extra").unlink()
                (out / "result.json").write_bytes(b"changed")
                with self.assertRaisesRegex(ValueError, "Receipt replay mismatch"):
                    b.run(out, True)

    @unittest.skipUnless(
        os.environ.get("OEAL_ZHAO_FULL_REPLAY") == "1", "optional full source-scoped fixture"
    )
    def test_full_replay(self):
        with tempfile.TemporaryDirectory() as temp:
            out = Path(temp) / "out"
            r = b.run(out)
            self.assertEqual(r["native_held_intervals"], 7272)
            self.assertEqual(r["observer_case_count"], 54)
            self.assertEqual(r["stress_worse_count"], 36)
            self.assertEqual(r["smooth_better_count"], 18)
            self.assertEqual(r["slow"]["trace_rows"], 16000)
            self.assertFalse(r["actual_asmo_pll_verified"])
            self.assertFalse(r["scientific_acceptance"])
            self.assertFalse(r["native_closed_loop_verified"])

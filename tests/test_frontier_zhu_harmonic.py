"""Bounded Zhu fixture compiler/guard tests; full replay optional."""

import math
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np

from benchmarks import frontier_zhu_harmonic as b


class TestFrontierZhuHarmonic(unittest.TestCase):
    def test_compiler_independent_old_state(self):
        model = b.build_controller()
        i = complex(0.2, 1.3)
        ih = complex(0.1, 1.2)
        F = complex(-40.0, -80.0)
        prior = complex(1.0, 5.0)
        W = np.array([[0.1, 0.2, -0.3], [1.0, 0.4, 0.5]])
        V = np.array([[0.5, -0.2], [0.1, 0.7]])
        y = np.array([math.cos(0.3), math.sin(0.3)])
        for mode in b.MODES:
            with self.subTest(mode=mode):
                c = b.compiled_controller(model, i, ih, F, prior, W, V, y, mode)
                d = b.direct_controller(i, ih, F, prior, W, V, y, mode)
                self.assertLess(b.max_controller_delta(c, d), 1e-10)
        base = b.compiled_controller(model, i, ih, F, prior, W, V, y, "baseline")
        self.assertEqual(base[3], 0j)
        np.testing.assert_array_equal(base[6], V)
        negative = b.compiled_controller(model, i, ih, F, prior, W, V, y, "total_prior")
        positive = b.compiled_controller(model, i, ih, F, prior, W, V, y, "wrong_sign")
        np.testing.assert_allclose(negative[6] - V, -(positive[6] - V), atol=1e-12)

    def test_guard_cases(self):
        self.assertIsNone(b.guard(1j, 10j))
        self.assertEqual(b.guard(8.1j, 10j), "current_ceiling")
        self.assertEqual(b.guard(1j, 200j), "voltage_ceiling")
        self.assertEqual(b.guard(complex(math.nan, 0), 1j), "nonfinite")

    def test_short_native_exact_replay(self):
        model = b.build_controller()
        for mode in b.MODES:
            a, s = b.run_case(250, mode, model, steps=20)
            r, _ = b.run_case(250, mode, steps=20)
            self.assertEqual(s["n"], 20)
            self.assertLess(np.max(abs(a[:, 2:4] - r[:, 2:4])), 1e-8)
            self.assertLess(s["compiler_direct_step_max"], 1e-8)
        with self.assertRaisesRegex(ValueError, "Unsupported"):
            b.run_case(0, "baseline", model)

    def test_tampered_source(self):
        with tempfile.TemporaryDirectory() as temp:
            p = Path(temp) / "source.md"
            p.write_text("tampered")
            with patch.object(b, "NOTE", p):
                with self.assertRaisesRegex(ValueError, "transcription identity"):
                    b.build_controller()

    def test_atomic_output_and_verify(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            out = root / "out"
            with patch.object(b, "render", side_effect=RuntimeError("failed")):
                with self.assertRaisesRegex(RuntimeError, "failed"):
                    b.run(out)
            self.assertFalse(out.exists())
            files = {"result.json": b"{}", "receipt.json": b"{}"}
            with patch.object(b, "render", return_value=files):
                b.run(out)
                b.run(out, verify_only=True)
                (out / "result.json").write_text("changed")
                with self.assertRaisesRegex(ValueError, "replay mismatch"):
                    b.run(out, verify_only=True)

    @unittest.skipUnless(os.environ.get("OEAL_ZHU_FULL_REPLAY"), "full replay opt-in")
    def test_full_replay_all_stops_and_lower_speed_failure(self):
        with tempfile.TemporaryDirectory() as temp:
            out = Path(temp) / "out"
            report = b.run(out)
            self.assertEqual(report["native_case_count"], 15)
            self.assertEqual(report["native_tick_count"], 51396)
            self.assertEqual(report["complete_count"], 9)
            self.assertEqual(report["guard_stop_count"], 6)
            cases = report["cases"]
            self.assertEqual([c["n"] for c in cases], list(b.EXPECTED))
            for rpm in (50, 100, 250):
                by_mode = {c["mode"]: c for c in cases if c["rpm"] == rpm}
                for name in ("base_prior", "wrong_sign"):
                    self.assertEqual(by_mode[name]["stop"]["reason"], "current_ceiling")
                for name in ("total_prior", "total_reproject"):
                    if rpm == 250:
                        self.assertLess(
                            by_mode[name]["vector_rms_A"], by_mode["baseline"]["vector_rms_A"]
                        )
                    else:
                        self.assertGreater(
                            by_mode[name]["vector_rms_A"], by_mode["baseline"]["vector_rms_A"]
                        )
            self.assertFalse(report["full_scientific_acceptance"])
            self.assertFalse(report["independent_hardware_verified"])

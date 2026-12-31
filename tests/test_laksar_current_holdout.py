"""Time-separated conditional map selection and source identity checks."""

import cmath
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np

from benchmarks import laksar_current_holdout as b


class TestLaksarHoldout(unittest.TestCase):
    def test_rotation_invariance_and_zero_guard(self):
        p1, p3 = 2 + 3j, -0.2 + 0.4j
        a = b.signature(p1, p3)
        u = cmath.exp(0.91j)
        q = b.signature(p1 * u, p3 * u**3)
        self.assertAlmostEqual(a["invariant_rad"], q["invariant_rad"], places=12)
        self.assertAlmostEqual(a["ratio"], q["ratio"], places=12)
        self.assertIsNone(b.signature(0j, p3)["invariant_rad"])
        self.assertIsNone(b.signature(p1, 0j)["ratio"])
        with self.assertRaises(ValueError):
            b.align(0j, p3, p1, 0.0)
        c = b.align(p1, p3, p1 * u, 0.2)
        self.assertAlmostEqual(abs(b.phasors(c)[1] - p3 * u**3), 0.0, places=12)

    def test_predeclared_ties_domain_and_holdout(self):
        w = np.array([10.0, 20.0])
        torque = np.array([0.0, 1.0, 2.0])
        vals = np.zeros((3, 2, 4))
        vals[:, 0, 0] = [2.0, 2.0, 3.0]
        vals[:, 0, 2] = [0.2, 0.3, 0.4]
        valid = np.ones((3, 2), dtype=bool)
        s = b.choose_rows(10.0, w, torque, vals, valid, 2.0)
        self.assertEqual(s["tie_rows"], [0, 1])
        self.assertEqual(s["near_rows"], [0, 1])
        self.assertEqual(
            b.choose_rows(200.0, w, torque, vals, valid, 2.0)["status"], "out_of_domain"
        )
        valid[:, 0] = False
        self.assertEqual(
            b.choose_rows(10.0, w, torque, vals, valid, 2.0)["status"], "no_valid_rows"
        )
        valid[:, 0] = True
        # Exact speed tie uses deterministic lower column; no holdout input to selection.
        self.assertEqual(b.choose_rows(15.0, w, torque, vals, valid, 2.0)["column"], 0)
        t = np.arange(900) * 0.0001
        # For a perfect fit the Gram residual subtracts three large, nearly
        # equal values. A few ulps of BLAS variation can become sqrt(eps)
        # RMS. Use exact sufficient statistics for 18 complete cycles and
        # dyadic coefficients, retaining an independent time-domain check.
        vals[0, 0, 2] = 0.25
        c = np.array([0.125, 2.0, 0.0, 0.25, 0.0])
        y = b.design(t, 200.0) @ c
        _, _, _, _, held = b.stats(t, y, 200.0)
        g = np.diag([900.0, 450.0, 450.0, 450.0, 450.0])
        r = g @ c
        yy = float(c @ r)
        zz = b.evaluate(s, vals, torque, c, held, g, r, yy, t, y, 200.0)
        self.assertEqual(zz["tied_best_count"], 2)
        self.assertEqual(len(zz["candidates"]), 2)
        self.assertEqual(zz["candidates"][0]["held_prediction_rms_A"], 0.0)
        self.assertEqual(zz["candidates"][0]["held_direct_rms_A"], 0.0)
        self.assertAlmostEqual(
            zz["candidates"][1]["held_prediction_rms_A"], 0.05 / np.sqrt(2), places=12
        )
        with self.assertRaisesRegex(ValueError, "independent held-out prediction RMS"):
            b.evaluate(s, vals, torque, c, held, g, r, yy + 1.0, t, y, 200.0)

        # Also exercise the full statistics path on a noncoherent record.
        vals[0, 0, 2] = 0.2
        c = np.array([0.1, 2.0, 0.0, 0.2, 0.0])
        noise = 0.01 * np.cos(2 * np.pi * 47 * t)
        y = b.design(t, 183.0) @ c + noise
        _, g, r, yy, held = b.stats(t, y, 183.0)
        zz = b.evaluate(s, vals, torque, c, held, g, r, yy, t, y, 183.0)
        self.assertAlmostEqual(
            zz["candidates"][0]["held_prediction_rms_A"], np.sqrt(np.mean(noise**2)), places=10
        )
        self.assertGreater(zz["candidates"][1]["held_prediction_rms_A"], 0.05)

    def test_atomic_source_guard(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d).resolve()
            src = root / "src"
            src.mkdir()
            with self.assertRaises(ValueError):
                b.check_source(src)
            with self.assertRaises(ValueError):
                b.publish(src, src / "inside.json")
            o = root / "result.json"
            o.symlink_to(root / "missing")
            with self.assertRaises(FileExistsError):
                b.publish(src, o)
            o.unlink()
            with patch.object(b, "run", return_value={"derived": 1}):
                with patch.object(b.os, "fsync", side_effect=OSError("injected")):
                    with self.assertRaises(OSError):
                        b.publish(src, o)
                self.assertFalse(o.exists())
                self.assertFalse(list(root.glob(".laksar-holdout-*")))
                b.publish(src, o)
                b.publish(src, o, verify_only=True)
                o.write_bytes(b"wrong")
                with self.assertRaises(ValueError):
                    b.publish(src, o, verify_only=True)

    def test_actual_source_aggregate(self):
        s = os.environ.get("OEAL_LAKSAR_HOLDOUT_SOURCE")
        r = os.environ.get("OEAL_LAKSAR_HOLDOUT_RESULT")
        if not s or not r:
            self.skipTest("exact operator-local source/result not supplied")
        b.check_source(Path(s))
        q = json.loads(Path(r).read_bytes())
        self.assertEqual(q["runner_sha256"], b.sha(Path(b.__file__).read_bytes()))
        self.assertEqual(q["dependency_sha256"], b.PINS)
        self.assertEqual(q["train_slice"], [0, 750000])
        self.assertEqual(q["hold_slice"], [750000, 1500000])
        self.assertTrue(q["paired_timebase_equal"])
        self.assertFalse(q["source_scope_machine2_confirmed"])
        self.assertFalse(q["independent_hardware_acceptance"])
        p, wrong, out, swap = q["branches"]
        self.assertEqual(p["near_count"], 5)
        self.assertEqual(p["tied_best_count"], 1)
        self.assertEqual(out["status"], "out_of_domain")
        best = next(x for x in p["candidates"] if x["tied_best"])
        self.assertGreater(best["held_third_error_A"], 1.5)
        self.assertGreater(best["held_prediction_rms_A"], q["held_baseline_train_fit_rms_A"])
        self.assertTrue(
            all(
                x["held_prediction_rms_A"] > q["held_baseline_train_fit_rms_A"]
                for x in p["candidates"]
            )
        )
        self.assertGreater(wrong["candidates"][0]["held_prediction_rms_A"], 3.0)
        self.assertGreater(swap["candidates"][0]["held_prediction_rms_A"], 20.0)


if __name__ == "__main__":
    unittest.main()

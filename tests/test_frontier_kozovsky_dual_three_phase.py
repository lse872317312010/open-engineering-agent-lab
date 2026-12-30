"""Guard, transform, adaptive RMS and optional exact source checks."""
import hashlib
import math
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np

from benchmarks import frontier_kozovsky_dual_three_phase as b


class TestKozovskyDualThreePhase(unittest.TestCase):
    def test_window_and_guard(self):
        m = b.build_window_model()
        self.assertEqual(b.window_length(m, 1000, 60), 180)
        self.assertEqual(b.window_length(m, 1000, 120), 360)
        for v in (0, -1, math.nan, math.inf):
            with self.assertRaises(ValueError):
                b.window_length(m, v, 60)
        with self.assertRaises(ValueError):
            b.window_length(m, 1000, 90)

    def test_source_pin(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "file"
            data = b"abcd"
            p.write_bytes(data)
            size, digest, md5 = len(data), b.sha(data), hashlib.md5(data).hexdigest()
            self.assertEqual(b.read_pinned(p, size, digest, md5), data)
            p.write_bytes(b"abce")
            with self.assertRaisesRegex(ValueError, "identity"):
                b.read_pinned(p, size, digest, md5)
            link = Path(tmp) / "link"
            link.symlink_to(p)
            with self.assertRaisesRegex(ValueError, "regular"):
                b.read_bounded(link, size)

    def test_native_and_wrong_rotation(self):
        t = np.linspace(0, 2*np.pi, 100)
        abc = np.column_stack((np.cos(t)+.5, np.cos(t-2*np.pi/3)+.5,
                               np.cos(t+2*np.pi/3)+.5))
        d = b.transform_audit(abc, t, np.cos(t), np.sin(t), np.ones(100, complex))
        self.assertLess(d["native_clarke_logged_basis_vs_logged_dq_A"]["maximum"], 1e-12)
        self.assertGreater(d["negative_wrong_rotation_vs_logged_dq_A"]["vector_rms"], 1)
        self.assertAlmostEqual(d["measured_zero_rms_A"], .5)

    def test_rms_adaptive_guard_and_parity(self):
        t = np.arange(2000)/10000
        ref = np.full(len(t), 1000.0)
        ref[:200] = 0
        phase = t*2*np.pi*(1000*10/60)
        abc = np.column_stack((np.cos(phase), np.sin(phase)))
        report = b.rms_audit(abc, ref, phase, b.build_window_model(), 60)
        self.assertGreater(report["admitted"], 0)
        self.assertGreater(report["rejected"]["nonpositive_speed_bin"], 0)
        self.assertGreater(report["rejected"]["cross_speed_bin"], 0)
        self.assertLess(report["prefix_vs_direct_rms_max_A"], 1e-10)
        self.assertEqual(report["candidate_count"],
                         report["admitted"]+sum(report["rejected"].values()))

    def test_atomic_replay(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp)
            out = p / "out"
            with patch.object(b, "render", side_effect=ValueError("failure")):
                with self.assertRaisesRegex(ValueError, "failure"):
                    b.run(p, out)
            self.assertFalse(out.exists())
            with patch.object(b, "render", return_value={"ok": True}):
                b.run(p, out)
                b.run(p, out, verify_only=True)
                (out/"result.json").write_bytes(b"tamper")
                with self.assertRaisesRegex(ValueError, "mismatch"):
                    b.run(p, out, verify_only=True)

    @unittest.skipUnless(os.environ.get("OEAL_KOZOVSKY_ROOT"), "exact sources absent")
    def test_actual_optional(self):
        result = b.render(Path(os.environ["OEAL_KOZOVSKY_ROOT"]))
        self.assertEqual(result["samples_total"], 830002)
        for run in result["runs"].values():
            self.assertEqual(run["duration_s"], 41.5)
            self.assertLess(
                run["transform_audit"]["1"]["native_clarke_logged_basis_vs_logged_dq_A"]["maximum"],
                3e-5
            )
            self.assertEqual([w["factor"] for w in run["adaptive_rms"]], [120, 60])
        self.assertFalse(result["independent_hardware_verified"])


if __name__ == "__main__":
    unittest.main()

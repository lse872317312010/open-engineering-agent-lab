"""Bounded source-clock reproduction and negative contracts."""

import os
import tempfile
import unittest
from pathlib import Path

import numpy as np

from benchmarks import frontier_zhang_flywheel as z


class TestZhangFlywheel(unittest.TestCase):
    def test_independent_stationary_and_issue_clock(self):
        w = 12000 * np.pi / 30
        i = 0.4 - 3j
        u = -22 + 50j
        a, b, c = z.terms(w)
        t = 0.013
        issued = u * np.exp(1j * w * (t - z.T))
        expected = a * i + b * u + c
        self.assertLess(abs(z.exact_hold(i, w, t, issued) - expected), 1e-12)
        self.assertLess(abs(z.native_hold(i, w, t, issued) - expected), 1e-7)
        wrong = u * np.exp(1j * w * t)
        self.assertGreater(abs(z.exact_hold(i, w, t, wrong) - expected), 0.1)

    def test_eq25_has_two_epoch_delay(self):
        i, g = z.ideal25(500, np.array([1j] * 6))
        self.assertEqual(i[0], 0j)
        self.assertEqual(i[1], 0j)
        self.assertEqual(i[2], g * 1j)
        self.assertAlmostEqual(g, 0.3126468922071741)

    def test_transcription_anchor_reject(self):
        s = z.paper_source.ingest_source(z.TRANS, citation=z.DOI, source_kind="transcription")
        m = z.make_spec(s, 12000 * np.pi / 30, 500, z.L)
        m["equations"][0]["anchor"]["sha256"] = "0" * 64
        with self.assertRaises(ValueError):
            z.algorithm_model.compile_model(m, s)

    def test_source_pin(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "source.pdf"
            p.write_bytes(b"wrong")
            with self.assertRaisesRegex(ValueError, "hash mismatch"):
                z.pinned(p, z.PDF_SHA)

    def test_actual_source_replay_if_available(self):
        root = os.getenv("OEAL_ZHANG_FLYWHEEL_SOURCE")
        if not root:
            self.skipTest("Operator-supplied exact PDF/figures not configured")
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "run"
            result = z.run(root, out)
            self.assertEqual(result["native_periods"], 12000)
            self.assertEqual(result["nominal_eq25_unclipped_cases_verified"], 3)
            self.assertTrue(result["nominal_eq25_high_speed_high_gain_failed"])
            self.assertEqual(result["cases"][3]["clip_count"], 4)
            self.assertFalse(result["author_eso_verified"])
            self.assertFalse(result["scientific_acceptance"])
            self.assertEqual(z.run(root, out, True), result)
            (out / "result.json").write_bytes(b"tamper")
            with self.assertRaisesRegex(ValueError, "replay mismatch"):
                z.run(root, out, True)


if __name__ == "__main__":
    unittest.main()

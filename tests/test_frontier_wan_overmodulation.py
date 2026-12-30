"""Fixed Wan scoped benchmark tests; no publication or hardware acceptance."""

import csv
import io
import json
import math
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np

from benchmarks import frontier_wan_overmodulation as wan


class WanFrontier(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.summary, cls.trace = wan.run_benchmark()

    def test_full_fixture_preserves_positive_and_negative_witnesses(self):
        report = self.summary
        self.assertEqual(report["doi"], wan.DOI)
        self.assertEqual(report["native_held_samples"], 960)
        self.assertEqual(report["trace_rows"], 480)
        self.assertEqual(report["native"]["cases"], 480)
        self.assertEqual(report["native"]["same_edge"], 192)
        self.assertEqual(report["native"]["outside_or_vertex"], 96)
        self.assertEqual(report["native"]["q_better"], 144)
        self.assertEqual(report["native"]["q_worse"], 144)
        self.assertEqual(report["native"]["q_tie"], 192)
        self.assertEqual(report["geo"]["raw_valid"], 133)
        self.assertEqual(report["geo"]["raw_negative"], 103)
        self.assertEqual(report["geo_by_M"]["1.0"]["negative"], 0)
        self.assertEqual(report["geo_by_M"]["1.1"]["negative"], 54)
        self.assertEqual(report["geo_by_M"]["1.25"]["negative"], 49)
        self.assertGreater(report["geo"]["max_clipped_error_v"], 200)
        self.assertGreater(report["native"]["max_eq18_literal_d_resid"], 1)
        self.assertLess(report["native"]["max_eq18_q_resid"], 1e-8)
        self.assertLess(report["native"]["max_native_step_error_a"], 1e-7)
        self.assertTrue(all(report["checks"].values()))
        self.assertFalse(report["publisher_pdf_binary_verified"])
        self.assertFalse(report["hardware_acceptance"])
        self.assertFalse(report["original_paper_acceptance"])
        self.assertEqual(report["native_closed_loop"], "not_evaluated")
        self.assertEqual(report["scientific_acceptance"], "not_evaluated")
        rows = list(csv.reader(io.StringIO(self.trace.decode())))
        self.assertEqual(rows[0], wan.COLUMNS)
        self.assertEqual(len(rows), 481)
        self.assertEqual(report["trace_sha256"], wan._sha(self.trace))
        self.assertEqual(report["trace_bytes"], len(self.trace))
        self.assertTrue(np.isfinite(np.array(rows[1:], dtype=float)).all())

    def test_independent_reference_zero_speed_closed_form(self):
        initial = np.array([-2.7, 4.1])
        voltage = np.array([87., -42.])
        theta = .73
        vd = voltage[0] * math.cos(theta) + voltage[1] * math.sin(theta)
        vq = voltage[1] * math.cos(theta) - voltage[0] * math.sin(theta)
        inductance = np.array([wan.LD, wan.LQ])
        steady = np.array([vd, vq]) / wan.RS
        expected = steady + (initial - steady) * np.exp(-wan.RS * wan.TS / inductance)
        np.testing.assert_allclose(
            wan.reference_step(initial, 0., theta, voltage), expected, atol=1e-12, rtol=0
        )
        with self.assertRaises(ValueError):
            wan.reference_step(initial, 1e12, theta, voltage)

    def test_barrier_sign_and_hexagon_scope(self):
        self.assertEqual(wan.barrier_interval(-6, 2), (3, None))
        self.assertEqual(wan.barrier_interval(6, 2), (0, None))
        self.assertEqual(wan.barrier_interval(6, -2), (0, 3))
        self.assertIsNone(wan.barrier_interval(-6, -2))
        self.assertEqual(wan.barrier_interval(6, 0), (0, None))
        self.assertIsNone(wan.barrier_interval(-6, 0))
        for vertex in wan.VERTICES:
            duty, reconstructed = wan.reconstruct(wan.project(2 * vertex))
            np.testing.assert_allclose(reconstructed, vertex, rtol=0, atol=1e-10)
            self.assertGreaterEqual(min(duty), -1e-12)
            self.assertLessEqual(max(duty), 1 + 1e-12)
        self.assertGreater(self.summary["native"]["max_circle_clip_loss_v"], 20)

    def test_source_and_native_pins(self):
        self.assertEqual(self.summary["source_sha256"], wan._sha(wan.SOURCE_ANCHORS.encode()))
        self.assertIn("pole-pair cell is blank", wan.SOURCE_ANCHORS)
        self.assertEqual(self.summary["source_sha256"], wan.SOURCE_SHA256)
        with patch.object(wan, "SOURCE_ANCHORS", "wrong"), self.assertRaises(ValueError):
            wan.run_benchmark()
        self.assertEqual(len(wan._pins()), 5)
        with patch.object(wan, "digest", return_value="wrong"), self.assertRaises(ValueError):
            wan._pins()

    def test_complete_output_verify_only_and_rejection(self):
        # Cheap IO-specific check using actual trace+summary from the full fixture;
        # run the real CLI with its native pin and runner receipt before integration.
        payloads = {
            "trace.csv": self.trace,
            "summary.json": wan._json(self.summary),
            "source-transcription.txt": wan.SOURCE_ANCHORS.encode(),
            "receipt.json": wan._json({"doi": wan.DOI, "scope": "test_io_only"}),
        }
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp) / "evidence"
            with patch.object(wan, "build_artifacts", return_value=payloads):
                self.assertEqual(wan.replay(output)["doi"], wan.DOI)
                original = {p.name: p.read_bytes() for p in output.iterdir()}
                self.assertEqual(wan.replay(output, verify_only=True)["doi"], wan.DOI)
                self.assertEqual(original, {p.name: p.read_bytes() for p in output.iterdir()})
                with self.assertRaises(ValueError):
                    wan.replay(output)
                path = output / "trace.csv"
                path.write_bytes(b"tampered but plausible")
                with self.assertRaises(ValueError):
                    wan.replay(output, verify_only=True)
                path.write_bytes(payloads["trace.csv"])
                extra = output / "extra.txt"
                extra.write_text("extra")
                with self.assertRaises(ValueError):
                    wan.replay(output, verify_only=True)
                extra.unlink()
                target = Path(tmp) / "same-trace.csv"
                target.write_bytes(payloads["trace.csv"])
                path.unlink()
                if hasattr(os, "symlink"):
                    try:
                        path.symlink_to(target)
                    except OSError:
                        self.skipTest("symlink not supported")
                    with self.assertRaises(ValueError):
                        wan.replay(output, verify_only=True)

    def test_actual_artifacts_are_self_consistent(self):
        payloads = wan.build_artifacts()
        receipt = json.loads(payloads["receipt.json"])
        summary = json.loads(payloads["summary.json"])
        self.assertEqual(receipt["trace_rows"], 480)
        self.assertEqual(receipt["source_sha256"], summary["source_sha256"])
        self.assertFalse(receipt["hardware_acceptance"])
        for name, sha in receipt["output_sha256"].items():
            self.assertEqual(sha, wan._sha(payloads[name]))


if __name__ == "__main__":
    unittest.main()
